"""为研究工具提供只读行情、新闻和财报，保留来源与时间。"""
from datetime import datetime, timedelta, timezone
import re

import numpy as np
import pandas as pd
import talib
from sqlalchemy import case, or_, select

from app.platform.database import get_session_factory
from app.modules.instruments.instrument_model import InstrumentDimension
from app.modules.quotes.models import AStockDailyBar, HKStockDailyBar, MainlandIndexDailyBar, HKIndexDailyBar
from app.modules.quotes.trading_calendar import SHANGHAI, completed_daily_date, session_close_at
from app.modules.quotes.delayed_snapshot_repository import market_rows
from app.modules.quotes.published_indices import published_indices
from app.modules.technical.service import aggregate
from app.modules.news.stock_events import collect
from app.modules.news.models import NewsArticle, NewsSource
from app.modules.news.stock_sentiment import linked_articles
from app.modules.fundamentals.models import FinancialReport, FinancialMetricValue, DailyValuation


def instrument(session, symbol):
    """按系统证券代码读取统一标识。"""
    return session.scalar(select(InstrumentDimension).where(InstrumentDimension.symbol == symbol))


def price_frame(symbol):
    """从已完成发布的日线聚合周期，不使用客户端图表价格。"""
    now = datetime.now(SHANGHAI)
    completed = completed_daily_date(symbol, now)
    with get_session_factory()() as session:
        stock = instrument(session, symbol)
        if stock:
            table = ((HKIndexDailyBar if stock.market == "HK" else MainlandIndexDailyBar)
                     if stock.instrument_type == "index" else
                     (HKStockDailyBar if stock.market == "HK" else AStockDailyBar))
            query = select(table).where(table.symbol == symbol, table.trade_date <= completed,
                                        table.fetched_at <= now, or_(table.trade_date < completed,
                                        table.fetched_at >= session_close_at(symbol, completed.isoformat())))
            if stock.instrument_type == "stock":
                query = query.where(table.adjust_mode == "none")
            rows = session.scalars(query.order_by(table.trade_date.desc()).limit(1500)).all()
            if rows:
                frame = pd.DataFrame([{
                    "date": r.trade_date, "open": float(r.open), "high": float(r.high),
                    "low": float(r.low), "close": float(r.close), "volume": float(r.volume or 0),
                } for r in reversed(rows)]).set_index("date")
                frame.index = pd.to_datetime(frame.index)
                source = {"provider": rows[0].provider, "source_api": rows[0].source_api,
                          "currency": rows[0].currency, "adjust": "none" if stock.instrument_type == "stock" else "index",
                          "fetched_at": rows[0].fetched_at.isoformat()}
                return frame, source
    return None, {}


def indicators(frame):
    """使用 TA-Lib 计算指标，预热不足的值保留为空。"""
    close = frame["close"].to_numpy(dtype=float)
    high = frame["high"].to_numpy(dtype=float)
    low = frame["low"].to_numpy(dtype=float)
    macd, signal, hist = talib.MACD(close)
    upper, middle, lower = talib.BBANDS(close)
    slow_k, slow_d = talib.STOCH(high, low, close)
    series = {
        "SMA20": talib.SMA(close, 20), "SMA50": talib.SMA(close, 50),
        "SMA200": talib.SMA(close, 200), "EMA20": talib.EMA(close, 20),
        "RSI14": talib.RSI(close, 14), "MACD": macd, "MACD_signal": signal, "MACD_hist": hist,
        "BB_upper": upper, "BB_middle": middle, "BB_lower": lower,
        "ATR14": talib.ATR(high, low, close, 14), "ADX14": talib.ADX(high, low, close, 14),
        "STOCH_K": slow_k, "STOCH_D": slow_d,
    }
    def value(number):
        return round(float(number), 6) if np.isfinite(number) else None
    return {name: {"latest": value(values[-1]), "previous": value(values[-2]) if len(values) > 1 else None}
            for name, values in series.items()}


def price_data(symbol, interval="1D", period="3mo", *, technical=False):
    """按请求范围返回行情，指标保留完整历史作为预热数据。"""
    frame, source = price_frame(symbol)
    if frame is None or frame.empty:
        return {"symbol": symbol, "status": "no_data", "interval": interval}
    expected = completed_daily_date(symbol, datetime.now(SHANGHAI))
    result = {"symbol": symbol, "interval": interval, "period": period, "as_of": frame.index[-1].date().isoformat(),
              "expected_completed_date": expected.isoformat(), "stale": frame.index[-1].date() < expected,
              "bars": len(frame), "source": source}
    if technical:
        result["indicators"] = indicators(aggregate(frame, interval))
    else:
        if period == "5d":
            selected = frame.tail(5)
        else:
            start = pd.Timestamp(datetime.now(SHANGHAI).date()) - pd.DateOffset(months=1 if period == "1mo" else 3)
            selected = frame.loc[frame.index >= start]
        result["range"] = ({"high": float(selected["high"].max()), "low": float(selected["low"].min()),
                            "open": float(selected["open"].iloc[0]), "close": float(selected["close"].iloc[-1])}
                           if not selected.empty else None)
        bars = aggregate(selected, interval) if not selected.empty else selected
        result["recent"] = [{"date": day.date().isoformat(), **{k: float(v) for k, v in row.items()}}
                            for day, row in bars.iterrows()]
    return result


def news_events(symbol, period="1mo", query=None):
    """复用证券新闻的主体识别、转载合并和规则方向。"""
    cutoff = datetime.now(timezone.utc)
    with get_session_factory()() as session:
        stock = instrument(session, symbol)
        if not stock:
            return {"symbol": symbol, "events": []}
        days = {"5d": 5, "1mo": 30, "3mo": 90}[period]
        statement = linked_articles(stock.instrument_id, cutoff).where(
            NewsArticle.published_at >= cutoff - timedelta(days=days))
        if query:
            statement = statement.where(NewsArticle.title.contains(query, autoescape=True) |
                                        NewsArticle.summary.contains(query, autoescape=True))
        rows = session.execute(statement
            .order_by(NewsArticle.published_at.desc()).limit(201)).mappings().all()
        events = collect(rows[:200], stock.name)
    # 返回样本范围，避免将有限的规则匹配结果解释为全部新闻。
    return {"symbol": symbol, "period": period, "query": query,
            "sample": {"scanned_articles": min(len(rows), 200), "article_limit_reached": len(rows) > 200,
                       "matched_events": len(events), "returned_events": min(len(events), 10)},
            "events": [{k: event[k] for k in
            ("id", "title", "source", "url", "published", "evidence", "kind", "label", "reports")}
            for event in events[:10]]}


def search_news(query, period="1mo", symbol=None):
    """按关键词检索实际新闻，优先返回匹配更多关键词的报道。"""
    now = datetime.now(timezone.utc)
    days = {"5d": 5, "1mo": 30, "3mo": 90}[period]
    terms = list(dict.fromkeys(re.split(r"[\s,，、;；|]+", query.strip())))[:6]
    terms = [term for term in terms if term]
    if not terms:
        return {"symbol": symbol, "query": query, "period": period, "articles": []}
    with get_session_factory()() as session:
        if symbol:
            stock = instrument(session, symbol)
            if not stock:
                return {"symbol": symbol, "articles": [], "status": "unknown_symbol"}
            statement = linked_articles(stock.instrument_id, now)
        else:
            statement = select(NewsArticle.article_id, NewsArticle.title, NewsArticle.summary,
                               NewsArticle.canonical_url, NewsArticle.published_at, NewsSource.source_name).join(
                                   NewsSource, NewsSource.source_id == NewsArticle.source_id).where(NewsArticle.fetched_at <= now)
        matches = [or_(NewsArticle.title.contains(term, autoescape=True),
                       NewsArticle.summary.contains(term, autoescape=True)) for term in terms]
        score = sum(case((match, 1), else_=0) for match in matches)
        rows = session.execute(statement.where(NewsArticle.published_at.between(now - timedelta(days=days), now),
            or_(*matches)).order_by(score.desc(), NewsArticle.published_at.desc()).limit(30)).mappings().all()
        return {"symbol": symbol, "query": query, "terms": terms, "period": period,
                "articles": [dict(row) for row in rows]}


def search_company_news(symbol, query, period="1mo"):
    """合并本地证券新闻与联网搜索，保留两种来源的区别。"""
    from app.adapters.web_search import SearchError, web_search
    local = search_news(query, period, symbol)
    with get_session_factory()() as session:
        stock = instrument(session, symbol)
        if not stock:
            return {"symbol": symbol, "local": local, "error": "未识别证券代码。"}
        name = stock.name
    try:
        external = web_search(f"{name} {query}", "news")
    except SearchError as exc:
        return {"symbol": symbol, "local": local, "web_error": str(exc)}
    return {"symbol": symbol, "local": local, "web": external}


def search_instruments(query):
    """按名称或证券代码查找候选标的。"""
    with get_session_factory()() as session:
        rows = session.scalars(select(InstrumentDimension).where(InstrumentDimension.is_active.is_(True),
            InstrumentDimension.name.icontains(query, autoescape=True) | InstrumentDimension.symbol.icontains(query, autoescape=True))
            .order_by(InstrumentDimension.symbol).limit(12)).all()
        return {"instruments": [{"symbol": row.symbol, "name": row.name, "market": row.market,
                                 "type": row.instrument_type} for row in rows]}


def company_financials(symbol):
    """读取已披露的合并报表原值和最近估值。"""
    with get_session_factory()() as session:
        stock = instrument(session, symbol)
        if not stock:
            return {"symbol": symbol, "reports": []}
        reports = session.scalars(select(FinancialReport)
            .where(FinancialReport.instrument_id == stock.instrument_id,
                   FinancialReport.statement_scope == "consolidated")
            .order_by(FinancialReport.report_period.desc(), FinancialReport.revision_no.desc()).limit(8)).all()
        output = []
        for report in reports:
            metrics = session.execute(select(FinancialMetricValue.metric_code, FinancialMetricValue.metric_value,
                FinancialMetricValue.reported_unit).where(FinancialMetricValue.report_id == report.report_id)).all()
            output.append({"period": report.report_period, "type": report.report_type,
                "revision": report.revision_no, "disclosed": report.disclosure_date,
                "currency": report.currency, "source": report.source, "url": report.source_url,
                "metrics": {code: {"value": float(value), "unit": unit} for code, value, unit in metrics}})
        value = session.scalar(select(DailyValuation).where(DailyValuation.instrument_id == stock.instrument_id)
                               .order_by(DailyValuation.trade_date.desc()).limit(1))
        valuation = ({"date": value.trade_date, "currency": value.currency, "pe_ttm": value.pe_ttm,
                      "pb": value.pb, "ps_ttm": value.ps_ttm} if value else None)
    return {"symbol": symbol, "reports": output, "valuation": valuation}


def stock_quote(symbol):
    """通过行情业务的已发布快照读取证券报价。"""
    with get_session_factory()() as session:
        stock = instrument(session, symbol)
        if not stock:
            return {"symbol": symbol, "status": "unknown_symbol"}
        if stock.instrument_type == "index":
            return next((row for row in market_snapshot({symbol})["indices"] if row["symbol"] == symbol),
                        {"symbol": symbol, "status": "no_data"})
        identity = {"symbol": stock.symbol, "name": stock.name, "market": stock.market}
    now = datetime.now(SHANGHAI)
    _, rows, metadata = market_rows([identity], "HKEX" if identity["market"] == "HK" else "CN", now)
    quote = next((row for row in rows if row["symbol"] == symbol), None)
    return {"symbol": symbol, "quote": quote, "publication": metadata} if quote else {"symbol": symbol, "status": "no_data"}


def market_snapshot(symbols=None, market=None):
    """仅返回已达到十五分钟发布边界的指数报价。"""
    if symbols is None:
        symbols = {"SSE:000001", "SZSE:399001", "SZSE:399006", "SSE:000300", "HKEX:HSI", "HKEX:HSTECH"}
    if market == "CN":
        symbols = {symbol for symbol in symbols if not symbol.startswith("HKEX:")}
    elif market == "HKEX":
        symbols = {symbol for symbol in symbols if symbol.startswith("HKEX:")}
    rows = published_indices(symbols)
    available = {row["symbol"] for row in rows}
    return {"indices": rows, "delay_minutes": 15, "missing_symbols": sorted(set(symbols) - available)}
