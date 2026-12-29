"""保留市场 API 协议；请求只读 PostgreSQL，不直接访问 AKShare。"""

from __future__ import annotations

import json
import logging
import math
import os
import re
from datetime import date, datetime, time as datetime_time, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query
from fastapi.responses import FileResponse
from app.modules.instruments.codes import INDEX_SYMBOLS,INDEX_CODE_BY_SYMBOL,_market_code,_stock_currency
from app.adapters.akshare.normalize import _number,_field,_provider_time,_quote_records,_index_records,_bar_time,_bar_records
from app.modules.quotes.session_selection import STOCK_QUOTE_DELAY_MINUTES,_mover_session_rows

BACK_DIRECTORY = Path(__file__).resolve().parents[3]
FRONT_DATA_DIRECTORY = BACK_DIRECTORY.parent / "stock-analysis-web" / "public" / "static" / "data"
LOGGER = logging.getLogger("market_data")
router = APIRouter(prefix="/api/v1")


@router.get("/market/breadth")
def market_breadth(market: str = Query(default="CN")) -> dict[str, Any]:
    """只读后台最近成功的广度计算，未就绪时明确返回错误。"""
    from app.platform.database import get_session_factory
    from app.modules.market_analysis.breadth_model import MarketBreadthSnapshot
    if market not in ("CN", "HKEX"):
        raise HTTPException(400, "不支持的市场")
    with get_session_factory()() as session:
        snapshot = session.get(MarketBreadthSnapshot, market)
        if snapshot is None:
            raise HTTPException(503, "市场广度正在计算，请稍后重试")
        from app.modules.quotes.trading_calendar import session_context, quote_market_status
        from datetime import timedelta
        now = datetime.now(timezone.utc)
        effective = now - timedelta(minutes=15)
        rep = "HKEX:00700" if market == "HKEX" else "SSE:600519"
        day = session_context(rep,effective)["session_date"]
        stale = snapshot.payload.get("session_date") != day
        if quote_market_status(rep,effective)=="open" and snapshot.payload.get("quote_as_of"):
            try:
                stamp=datetime.fromisoformat(snapshot.payload["quote_as_of"])
                stale=stale or stamp.tzinfo is None or effective-stamp>timedelta(minutes=30 if market=="HKEX" else 15)
            except (TypeError,ValueError):stale=True
        partial = snapshot.payload.get("sample_size", 0) < snapshot.payload.get("universe_size", 0)
        return _envelope({**snapshot.payload,"snapshot_stale":stale}, data_mode="stale" if stale else "delayed", provider="本地真实行情计算",
                         source_api="market_breadth_snapshot", as_of=snapshot.payload.get("quote_as_of") or snapshot.payload["session_date"],
                         fetched_at=snapshot.computed_at, warning="展示最近成功计算的市场广度（非目标交易日）" if stale else "当日样本尚未完全覆盖" if partial else None)





















def _envelope(
    data: Any,
    *,
    data_mode: str,
    provider: str,
    source_api: str,
    as_of: str | None,
    fetched_at: datetime | str | None = None,
    warning: str | None = None,
) -> dict[str, Any]:
    """按前端 ApiResponse 结构返回数据与来源状态。"""
    fetched_text = fetched_at.isoformat() if isinstance(fetched_at, datetime) else fetched_at
    fetched_text = fetched_text or datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    return {
        "data": data,
        "status": "success" if data_mode in {"live", "delayed"} else "stale",
        "source": "backend",
        "as_of": as_of,
        "updated_at": fetched_text,
        "error": None,
        "data_mode": data_mode,
        "provider": provider,
        "source_api": source_api,
        "fetched_at": fetched_text,
        "warning": warning,
    }


def _database_payload(items: list[dict[str, Any]], data: Any) -> dict[str, Any]:
    """依据最近采集时间生成数据库响应元信息。"""
    fetched_rows = [item.get("fetched_at") for item in items if item.get("fetched_at")]
    # 先把数据库时间和来源字符串统一成带时区的对象，避免混合类型比较报错。
    normalized_times = []
    for value in fetched_rows:
        try:
            timestamp = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            continue
        normalized_times.append(timestamp if timestamp.tzinfo else timestamp.replace(tzinfo=timezone.utc))
    fetched_at = max(normalized_times, default=datetime.now(timezone.utc))
    stale_hours = max(1, int(os.getenv("MARKET_STALE_AFTER_HOURS", "36")))
    mode = "stale_cache" if (datetime.now(timezone.utc) - fetched_at).total_seconds() > stale_hours * 3600 else "live"
    providers = list(dict.fromkeys(item.get("provider") for item in items if item.get("provider")))
    sources = list(dict.fromkeys(item.get("source_api") for item in items if item.get("source_api")))
    as_of = max((str(item["as_of"]) for item in items if item.get("as_of")), default=None)
    return _envelope(
        data,
        data_mode=mode,
        provider="；".join(providers) or "PostgreSQL 行情库",
        source_api=" + ".join(sources) or "postgresql",
        as_of=as_of,
        fetched_at=fetched_at,
        warning="数据库中的行情较旧，请稍后查看同步任务状态。" if mode == "stale_cache" else None,
    )


def _read_json(path: Path) -> dict[str, Any] | None:
    """读取项目内公开快照文件，缺失或格式损坏时返回空值。"""
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
        return value if isinstance(value, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _stock_market(value: str | None) -> str:
    """验证并归一化股票筛选市场。"""
    market = (value or "CN").upper()
    if market in {"CN", "SSE", "SZSE", "BSE", "HKEX"}:
        return market
    raise HTTPException(status_code=400, detail="仅支持中国大陆与中国香港市场。")


def _parse_stock_path(code: str) -> tuple[str, str, str]:
    """解析股票详情或历史行情路径中的大陆、香港代码。"""
    normalized = _market_code(code)
    if not normalized:
        digits = re.sub(r"\D", "", code)
        if digits and len(digits) <= 5:
            normalized = _market_code(digits, "HK")
    if not normalized:
        raise HTTPException(status_code=400, detail="仅支持中国大陆六位代码和中国香港股票代码。")
    return normalized


def _get_quotes_payload(market: str) -> dict[str, Any]:
    """读取 PostgreSQL 最近行情。"""
    try:
        from app.modules.quotes.market_repository import get_quotes

        items = get_quotes(market)
        if items:
            return _database_payload(items, items)
    except Exception:
        LOGGER.warning("读取 PostgreSQL 股票报价失败：%s", market)
    raise HTTPException(status_code=503, detail="数据库中暂时没有该市场的股票报价。")


def _get_indices_payload(market: str) -> dict[str, Any]:
    """读取 PostgreSQL 指数报价。"""
    try:
        from app.modules.quotes.market_repository import get_indices

        items = get_indices(market)
        if items:
            return _database_payload(items, items)
    except Exception:
        LOGGER.warning("读取 PostgreSQL 指数报价失败：%s", market)
    raise HTTPException(status_code=503, detail="数据库中暂时没有该市场的指数报价。")


def _filtered_quotes(items: list[dict[str, Any]], market: str) -> list[dict[str, Any]]:
    """按 SSE、SZSE、BSE、CN 或 HKEX 筛选已标准化行情。"""
    if market == "CN":
        return [item for item in items if item["market"] in {"SSE", "SZSE", "BSE"}]
    if market == "HKEX":
        return [item for item in items if item["market"] == "HKEX"]
    return [item for item in items if item["market"] == market]


def _cached_stock_logo(symbol: str) -> str | None:
    """只返回已落盘图标的同源接口地址，不把远端地址传给前端。"""
    from app.modules.instruments.logos import local_logo_url

    return local_logo_url(symbol)


def _period_start(period: str) -> date | None:
    """根据图表范围计算交易日查询的最早日期。"""
    days = {"1天": 3, "1个月": 32, "3个月": 100, "1年": 370, "5年": 1830}
    return date.today() - timedelta(days=days[period]) if period in days else None


def _aggregate_bars(bars: list[dict[str, Any]], interval: str) -> list[dict[str, Any]]:
    """由日 K 按自然周、月、年聚合，不插值或混合复权口径。"""
    if interval == "1D":
        local_now = datetime.now(timezone(timedelta(hours=8)))
        current_date = local_now.date()
        for bar in bars:
            try:
                trade_day = date.fromisoformat(str(bar["time"])[:10])
            except ValueError:
                bar["is_complete"] = False
                continue
            bar["is_complete"] = trade_day < current_date or (
                trade_day == current_date and local_now.time() >= datetime_time(16, 15)
            )
        return bars
    grouped: dict[str, list[dict[str, Any]]] = {}
    for bar in bars:
        try:
            trade_day = date.fromisoformat(str(bar["time"])[:10])
        except ValueError:
            continue
        if interval == "1W":
            key = trade_day.strftime("%G-W%V")
        elif interval == "1M":
            key = trade_day.strftime("%Y-%m")
        else:
            key = trade_day.strftime("%Y")
        grouped.setdefault(key, []).append(bar)

    today = date.today()
    result = []
    for key, entries in grouped.items():
        last_day = date.fromisoformat(str(entries[-1]["time"])[:10])
        if interval == "1W":
            start_time = entries[0]["time"]
            current_key = today.strftime("%G-W%V")
        elif interval == "1M":
            start_time = f"{key}-01"
            current_key = today.strftime("%Y-%m")
        else:
            start_time = f"{key}-01-01"
            current_key = today.strftime("%Y")
        result.append({
            "time": start_time,
            "open": entries[0]["open"],
            "high": max(item["high"] for item in entries),
            "low": min(item["low"] for item in entries),
            "close": entries[-1]["close"],
            "volume": sum(item.get("volume") or 0 for item in entries),
            "turnover": sum(item.get("turnover", 0) for item in entries),
            "currency": entries[-1].get("currency"),
            "adjust": entries[-1].get("adjust"),
            "is_complete": key != current_key and last_day < today,
        })
    return result


def _intraday_payload(kind: str, symbol: str, *, full_day: bool = False) -> dict[str, Any]:
    """一分钟视图只读真实采集记录，缺失时不回退为演示曲线或日线。"""
    from app.modules.quotes.intraday_repository import SHANGHAI, shanghai_now

    now = shanghai_now()
    today = now.date()
    from app.modules.quotes.trading_calendar import quote_market_status, session_context

    context = session_context(symbol, now)
    selected_day = date.fromisoformat(context["session_date"])
    market_status = quote_market_status(symbol, now)

    def local_bar_time(bar: dict[str, Any]) -> datetime:
        """来源时间统一到上海时区后再判断日期与未来记录。"""
        moment = datetime.fromisoformat(bar["time"])
        return moment.replace(tzinfo=SHANGHAI) if moment.tzinfo is None else moment.astimezone(SHANGHAI)

    from app.adapters.akshare.tencent_hk import HK_TIMELINE_INDICES
    unsupported = kind == "index" and symbol.startswith("HKEX:") and symbol not in HK_TIMELINE_INDICES
    market = "HKEX" if symbol.startswith("HKEX:") else "CN"
    bars = []
    baseline = None
    previous_session_fallback = kind == "stock" and context.get("display_mode") == "previous_session"
    if not unsupported:
        try:
            from app.modules.quotes.intraday_repository import get_intraday_bars, previous_close

            # A 股和港股统一只释放 15 分钟前已经完整形成的分钟线。
            publish_before = now - timedelta(minutes=STOCK_QUOTE_DELAY_MINUTES) if kind == "stock" else now

            def read_published_day(trade_day: date) -> list[dict[str, Any]]:
                """读取指定交易日且已进入发布窗口的分钟记录。"""
                return [
                    bar for bar in get_intraday_bars(kind, symbol, trade_day)
                    if local_bar_time(bar).date() == trade_day and local_bar_time(bar) <= publish_before
                ]

            bars = read_published_day(selected_day)
            # 闭市或午休时若目标日没有可发布分钟线，最多回看三个交易日。
            # 开市期间不回退旧数据，避免把过期行情伪装成当日行情。
            if kind == "stock" and not bars and market_status != "open":
                from app.modules.quotes.trading_calendar import _calendar

                calendar = _calendar(market)
                candidate = calendar.date_to_session(selected_day.isoformat(), direction="previous")
                for _ in range(3):
                    candidate_day = candidate.date()
                    candidate_bars = read_published_day(candidate_day)
                    if candidate_bars:
                        selected_day = candidate_day
                        bars = candidate_bars
                        previous_session_fallback = True
                        context["session_date"] = candidate_day.isoformat()
                        context["display_mode"] = "previous_session"
                        break
                    candidate = calendar.previous_session(candidate)

            if bars:
                baseline = previous_close(kind, symbol, date.fromisoformat(bars[-1]["time"][:10]))
        except Exception:
            LOGGER.warning("读取一分钟行情失败：%s", symbol)
    # 总览按交易日展示已发布的分钟线，过滤午休及盘外记录，不补造价格。
    session_templates = (
        (("morning", "上午", "09:30", "12:00"), ("afternoon", "下午", "13:00", "16:00"))
        if market == "HKEX"
        else (("morning", "上午", "09:30", "11:30"), ("afternoon", "下午", "13:00", "15:00"))
    )
    day_view = full_day
    if day_view:
        windows = [(datetime_time.fromisoformat(start), datetime_time.fromisoformat(end))
                   for _, _, start, end in session_templates]
        bars = [bar for bar in bars if any(start <= local_bar_time(bar).time() <= end for start, end in windows)]
    data = {
        "symbol": symbol, "market": market, "interval": "1m", "adjust": "none", "timezone": "Asia/Shanghai",
        "bars": bars, "whitespace": [], **context,
        "market_status": market_status,
        "is_previous_session": previous_session_fallback,
        "active_session": None, "previous_close": baseline,
        "ohlc_available": bool(bars) and all(all(bar.get(key) is not None for key in ("open","high","low")) for bar in bars),
        "delay_minutes": STOCK_QUOTE_DELAY_MINUTES if kind == "stock" else 0,
        "delay_seconds": STOCK_QUOTE_DELAY_MINUTES * 60 if kind == "stock" else 0,
        "is_delayed": kind == "stock",
    }
    if not bars:
        missing = f"{selected_day.isoformat()} 暂无已保存的分时行情，开市采集到数据后自动更新。"
        warning = "AKShare 官方接口暂未覆盖香港指数分时；港股个股支持分钟行情。" if unsupported else missing
        return _envelope(data, data_mode="unavailable", provider="AKShare", source_api="intraday", as_of=None, warning=warning)
    if day_view and kind == "index":
        return _database_payload(bars, data)
    # 以最新真实分钟所属时段决定图表窗口，A 股下午固定为 13:00–15:00。
    latest_time = local_bar_time(bars[-1])
    active_session = None if day_view else next((
        {"name": name, "label": label, "start": start, "end": end}
        for name, label, start, end in session_templates
        if datetime_time.fromisoformat(start) <= latest_time.time().replace(tzinfo=None) <= datetime_time.fromisoformat(end)
    ), None)
    if active_session:
        session_start = datetime_time.fromisoformat(active_session["start"])
        session_end = datetime_time.fromisoformat(active_session["end"])
        bars = [
            bar for bar in bars
            if session_start <= local_bar_time(bar).time().replace(tzinfo=None) <= session_end
        ]
        data["bars"] = bars
        data["session_date"] = local_bar_time(bars[-1]).date().isoformat()
        data["active_session"] = active_session

        # 用无价格点固定当前时段的首尾刻度，午休和缺失分钟仍不生成行情。
        session_day = data["session_date"]
        first = datetime.fromisoformat(f"{session_day}T{active_session['start']}:00+08:00")
        final = datetime.fromisoformat(f"{session_day}T{active_session['end']}:00+08:00")
        actual_times = {local_bar_time(bar).isoformat(timespec="seconds") for bar in bars}
        while first <= final:
            stamp = first.isoformat(timespec="seconds")
            if stamp not in actual_times:
                data["whitespace"].append({"time": stamp})
            first += timedelta(minutes=1)
    else:
        data["bars"] = bars
    data["ohlc_available"] = bool(bars) and all(all(bar.get(key) is not None for key in ("open","high","low")) for bar in bars)
    payload = _database_payload(bars, data)
    if kind == "stock":
        payload.update({
            "status": "success",
            "data_mode": "delayed",
            "delay_minutes": STOCK_QUOTE_DELAY_MINUTES,
            "delay_seconds": STOCK_QUOTE_DELAY_MINUTES * 60,
            "is_delayed": True,
            "warning": (
                f"当前非交易时段，展示最近可用交易时段数据；行情固定延迟 {STOCK_QUOTE_DELAY_MINUTES} 分钟发布。"
                if previous_session_fallback else f"行情固定延迟 {STOCK_QUOTE_DELAY_MINUTES} 分钟发布。"
            ),
        })
    return payload


def _index_period_payload(symbol: str, period: str, *, full_day: bool = False) -> dict[str, Any]:
    """单日读取真实一分钟行情，其余周期继续读取已有指数日线。"""
    market = "HKEX" if symbol.startswith("HKEX:") else "CN"
    if period == "1天":
        return _intraday_payload("index", symbol, full_day=full_day)
    start_date = _period_start(period)
    try:
        from app.modules.quotes.market_repository import get_index_bars

        bars = get_index_bars(symbol, start_date)
        if bars:
            if market == "HKEX" and period == "1天":
                bars = bars[-1:]
            return _database_payload(bars, {"symbol": symbol, "interval": "1D", "bars": bars})
    except Exception:
        LOGGER.warning("读取 PostgreSQL 指数日 K 失败：%s", symbol)
    raise HTTPException(status_code=503, detail="数据库中暂时没有该指数的历史 K 线。")


@router.get("/market/indices")
def market_indices(market: str = Query(default="CN")) -> dict[str, Any]:
    """返回中国大陆或中国香港指数报价。"""
    from app.modules.quotes.trading_calendar import quote_market_status
    from app.modules.quotes.intraday_repository import shanghai_now

    selected_market = _stock_market(market)
    payload = _get_indices_payload(selected_market)
    now = shanghai_now()
    # 数据库快照也可判断交易状态，但没有实测分钟时点就不给出延时。
    items = [{"market_status": quote_market_status(item["symbol"], now), "quote_age_seconds": None, **item}
             for item in payload["data"]]
    return {**payload, "data": {"indices": items}}


@router.get("/market/community-trends")
def community_trends(market: str = Query(default="CN")) -> dict[str, Any]:
    """公开社区趋势名单配合本地行情，名单和报价分别标注来源及时点。"""
    from app.modules.market_analysis.community import SOURCE_URLS, get_community_trends
    from app.modules.quotes.market_repository import get_quotes_for_symbols
    from app.modules.quotes.intraday_repository import SHANGHAI, shanghai_now
    from app.modules.quotes.trading_calendar import observed_quote_age, quote_market_status

    selected_market = _stock_market(market)
    ranking = get_community_trends(selected_market)
    if not ranking:
        raise HTTPException(status_code=503, detail="社区趋势名单暂未采集成功")
    quotes = get_quotes_for_symbols([item["symbol"] for item in ranking])
    by_symbol = {item["symbol"]: item for item in quotes}
    now = shanghai_now()
    items = []
    for ranked in ranking:
        quote = by_symbol.get(ranked["symbol"], {})
        status = quote_market_status(ranked["symbol"], now)
        age = None
        raw_time = str(quote.get("as_of") or "")
        if re.match(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}", raw_time):
            try:
                timestamp = datetime.fromisoformat(raw_time.replace("Z", "+00:00"))
                timestamp = timestamp.replace(tzinfo=SHANGHAI) if timestamp.tzinfo is None else timestamp
                observed = now if status == "open" else quote.get("fetched_at")
                if observed:
                    age = observed_quote_age(ranked["symbol"], timestamp, observed)
            except ValueError:
                pass
        items.append({**quote, **ranked, "market_status": status, "quote_age_seconds": age})
    return _database_payload(quotes, {
        "items": items, "list_source": "TradingView 社区趋势",
        "list_source_url": SOURCE_URLS[selected_market], "list_as_of": ranking[0]["list_as_of"],
    })


@router.get("/market/overview")
def market_overview(market: str = Query(default="CN")) -> dict[str, Any]:
    """返回数据库中的指数、涨跌家数和该市场本币成交额。"""
    selected_market = _stock_market(market)
    from app.modules.quotes.market_repository import get_quotes
    from app.modules.quotes.delayed_snapshot_repository import market_rows
    from app.modules.quotes.intraday_repository import shanghai_now
    index_payload = _get_indices_payload(selected_market)
    currency = "HKD" if selected_market == "HKEX" else "CNY"
    universe = [quote for quote in _filtered_quotes(get_quotes(selected_market),selected_market)
                if quote.get("currency") == currency]
    target, quotes, snapshot_meta = market_rows(universe,selected_market,shanghai_now())
    universe_count = snapshot_meta["universe_count"]
    quotes = [q for q in quotes if q.get("currency") == currency]
    advances = sum(1 for item in quotes if item["change"] > 0)
    declines = sum(1 for item in quotes if item["change"] < 0)
    unchanged = sum(1 for item in quotes if item["change"] == 0)
    data = {
        "indices": index_payload["data"],
        **snapshot_meta, "session_date": target.isoformat(), "sample_size": len(quotes), "universe_size": universe_count,
        "advancing_count": advances,
        "declining_count": declines,
        "unchanged_count": unchanged,
        "turnover": sum(item.get("turnover", 0.0) for item in quotes),
        "currency": currency,
    }
    result = _database_payload(quotes, data)
    result.update(as_of=snapshot_meta["quote_as_of"],data_mode="stale" if snapshot_meta["snapshot_stale"] else "delayed" if quotes else "unavailable",
                  warning=f"{target} 单批次截面，覆盖 {len(quotes)}/{universe_count} 只；指数独立标注其时点")
    return result





@router.get("/market/movers")
def market_movers(
    market: str = Query(default="CN"),
    limit: int = Query(default=10, ge=1, le=50),
    include_preview: bool = False,
) -> dict[str, Any]:
    """按 PostgreSQL 中已保存的行情生成市场涨跌榜。"""
    from app.modules.quotes.trading_calendar import SHANGHAI, observed_quote_age, quote_market_status
    from app.modules.quotes.intraday_repository import shanghai_now

    selected_market = _stock_market(market)
    from app.modules.quotes.market_repository import get_quotes
    from app.modules.quotes.delayed_snapshot_repository import market_rows
    universe = _filtered_quotes(get_quotes(selected_market),selected_market)
    now = shanghai_now()
    target, items, snapshot_meta = market_rows(universe,selected_market,now)
    mover_items = [item for item in items if selected_market != "CN" or item["market"] in {"SSE","SZSE"}]
    # 首页榜单沿用沪深股票范围，不混入北交所股票。
    denominator = len([q for q in universe if q["market"] in {"SSE","SZSE"}]) if selected_market=="CN" else snapshot_meta["universe_count"]
    denominator = max(denominator,len(mover_items))
    coverage = {**snapshot_meta,"session_date":target.isoformat(),"ranked_count":len(mover_items),
                "quote_universe_count":denominator,"is_partial":len(mover_items)<denominator}
    gainers = sorted((item for item in mover_items if item["change_percent"] > 0), key=lambda item: item["change_percent"], reverse=True)[:limit]
    losers = sorted((item for item in mover_items if item["change_percent"] < 0), key=lambda item: item["change_percent"])[:limit]
    active = sorted(mover_items, key=lambda item: item.get("turnover", 0.0), reverse=True)[:limit]
    # 成交量榜使用相同发布截面，按股数排序，保留原成交额榜的口径。
    volume = sorted(
        (item for item in mover_items if item.get("volume") is not None),
        key=lambda item: item["volume"], reverse=True,
    )[:limit]
    for item in mover_items:
        low, high = item.get("low"), item.get("high")
        item["volatility"] = (high - low) / low * 100 if low and high and 0 < low <= high else None
    volatile = sorted(
        (item for item in mover_items if item.get("volatility") is not None),
        key=lambda item: item["volatility"],
        reverse=True,
    )[:limit]

    def with_session_metadata(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """根据数据源行情时点和交易所日历，附加可验证的延时与开市状态。"""
        now = shanghai_now()
        enriched = []
        for item in rows:
            status = quote_market_status(item["symbol"], now)
            age = None
            source_time = item.get("as_of")
            collected_time = item.get("fetched_at")
            try:
                timestamp = source_time if isinstance(source_time, datetime) else datetime.fromisoformat(str(source_time).replace("Z", "+00:00"))
                if timestamp.tzinfo is None:
                    timestamp = timestamp.replace(tzinfo=SHANGHAI)
                observed = now if status == "open" else collected_time
                if observed is not None:
                    if not isinstance(observed, datetime):
                        observed = datetime.fromisoformat(str(observed).replace("Z", "+00:00"))
                    if observed.tzinfo is None:
                        observed = observed.replace(tzinfo=SHANGHAI)
                    age = observed_quote_age(item["symbol"], timestamp, observed)
            except (TypeError, ValueError):
                # 缺少或无法解析数据源时点时不推测延时，只保留真实开市状态。
                age = None
            enriched.append({**item, "market_status": status, "quote_age_seconds": age})
        return enriched

    gainers = with_session_metadata(gainers)
    losers = with_session_metadata(losers)
    active = with_session_metadata(active)
    volatile = with_session_metadata(volatile)
    # 只读取当前可见股票的本地图标清单，保持每个榜单里的独立行都能拿到地址。
    volume = with_session_metadata(volume)
    visible_rows = (*gainers, *losers, *active, *volatile, *volume)
    from app.modules.instruments.logos import local_logo_urls

    local_logos = local_logo_urls(list(dict.fromkeys(row["symbol"] for row in visible_rows)))
    for item in visible_rows:
        item["logo_url"] = local_logos.get(item["symbol"])
    data = {"gainers": gainers, "losers": losers, "active": active, "volume": volume, "volatile": volatile, **coverage}
    # 仅市场总览需要预览，同一股票跨榜出现也只返回一条序列。
    if include_preview and snapshot_meta.get("snapshot_finished_at"):
        from app.modules.quotes.delayed_snapshot_repository import published_previews

        symbols = {row["symbol"] for row in (*gainers, *losers, *volume, *volatile)}
        try:
            data["previews"] = published_previews(
                selected_market, target, now, symbols, snapshot_meta["snapshot_finished_at"]
            )
        except Exception:
            LOGGER.exception("榜单分时预览读取失败：%s", selected_market)
            data["preview_error"] = True
    result = _database_payload(items, data)
    result.update(data_mode="stale" if snapshot_meta["snapshot_stale"] else "delayed" if items else "unavailable",
                  status="success" if items else "stale",
                  warning=("最新盘中快照尚未就绪或已滞后；展示最近可用行情。" if snapshot_meta["snapshot_stale"] else
                           f"{target} 行情仅覆盖 {len(mover_items)}/{denominator} 只，排名可能不完整。" if coverage["is_partial"] else None))
    return result


@router.get("/stocks/quotes")
def stock_quotes(symbols: str = Query(min_length=1, max_length=5000)) -> dict[str, Any]:
    """按最多 100 个交易代码从数据库批量读取报价。"""
    from app.modules.quotes.trading_calendar import quote_market_status
    from app.modules.quotes.intraday_repository import shanghai_now

    requested = [_parse_stock_path(value.strip()) for value in symbols.split(",") if value.strip()]
    if not requested or len(requested) > 100:
        raise HTTPException(status_code=400, detail="一次最多查询 100 个股票代码。")
    markets = list(dict.fromkeys("HKEX" if exchange == "HKEX" else "CN" for exchange, _, _ in requested))
    payloads = [_get_quotes_payload(market) for market in markets]
    by_symbol = {item["symbol"]: item for payload in payloads for item in payload["data"]}
    items = [by_symbol[symbol] for _, _, symbol in requested if symbol in by_symbol]
    if not items:
        raise HTTPException(status_code=404, detail="数据库中没有请求的股票报价。")
    now = shanghai_now()
    items = [{**item, "market_status": quote_market_status(item["symbol"], now)} for item in items]
    modes = {payload["data_mode"] for payload in payloads}
    mode = "live" if modes == {"live"} else "stale_cache" if "stale_cache" in modes else "local_fallback"
    return _envelope(
        {"items": items},
        data_mode=mode,
        provider="；".join(dict.fromkeys(payload["provider"] for payload in payloads)),
        source_api=" + ".join(dict.fromkeys(payload["source_api"] for payload in payloads)),
        as_of=max((str(item["as_of"]) for item in items if item.get("as_of")), default=None),
        warning=" ".join(dict.fromkeys(payload["warning"] for payload in payloads if payload.get("warning"))) or None,
    )


@router.get("/market/stocks/screener")
def stock_screener(
    rank: str = Query(default="all-stocks", max_length=48),
    category: str = Query(default="overview", max_length=32),
    search: str | None = Query(default=None, max_length=100),
    sort: str = Query(default="TickerUniversal", max_length=80),
    order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=200),
) -> dict[str, Any]:
    """分页读取中国股票筛选表；行情、估值和基本面仍由各自业务存储提供。"""
    from app.modules.market_analysis.all_stocks import get_stock_screener_page

    try:
        return get_stock_screener_page(
            rank=rank,
            category=category,
            search=search,
            sort=sort,
            order=order,
            page=page,
            page_size=page_size,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/stocks")
def stocks(
    market: str | None = Query(default=None),
    sector: str | None = Query(default=None, max_length=120),
    industry: str | None = Query(default=None, max_length=120),
    search: str | None = Query(default=None, max_length=100),
    sort: str = Query(default="code"),
    order: str = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
) -> dict[str, Any]:
    """提供大陆或香港现货清单与分页搜索。"""
    selected_market = _stock_market(market)
    payload = _get_quotes_payload(selected_market)
    items = _filtered_quotes(payload["data"], selected_market)
    if sector and sector.strip():
        selected_sector = sector.strip().casefold()
        items = [item for item in items if str(item.get("sector") or "").strip().casefold() == selected_sector]
    if industry and industry.strip():
        selected_industry = industry.strip().casefold()
        items = [item for item in items if str(item.get("industry") or "").strip().casefold() == selected_industry]
    if search:
        needle = search.strip().lower()
        items = [item for item in items if needle in item["code"].lower() or needle in item["symbol"].lower() or needle in item["name"].lower()]
    sort_fields = {"code": "code", "name": "name", "sector": "sector", "industry": "industry", "price": "price", "change_percent": "change_percent", "volume": "volume"}
    field = sort_fields.get(sort, "")
    if not field:
        raise HTTPException(status_code=400, detail="不支持该行情排序字段。")
    if field in {"code", "name", "sector", "industry"}:
        items.sort(key=lambda item: (item.get(field) is None, str(item.get(field) or "").casefold()), reverse=order.lower() == "desc")
    else:
        items.sort(key=lambda item: (item.get(field) is None, item.get(field) or 0), reverse=order.lower() == "desc")
    total = len(items)
    start = (page - 1) * page_size
    # 只对当前页批量查询本地图标，避免客户端按股票代码猜测图片地址。
    from app.modules.instruments.logos import with_local_logos

    visible = with_local_logos(items[start:start + page_size])
    return {**payload, "data": {"items": visible, "total": total, "page": page, "page_size": page_size}}


@router.get("/stocks/{code}/bars")
def stock_bars(
    code: str,
    interval: str = Query(default="1D"),
    adjust: str | None = Query(default=None),
    range: str | None = Query(default=None),
    include_preview: bool = False,
    full_day: bool = False,
) -> dict[str, Any]:
    """一天范围读取不复权一分钟行情，其余周期按指定口径读取和聚合日 K。"""
    _, _, symbol = _parse_stock_path(code)
    if interval == "1m" or (interval == "1D" and range == "1天"):
        if adjust is not None and adjust != "none":
            raise HTTPException(status_code=400, detail="一分钟行情仅支持不复权 none。")
        if full_day:
            # 详情页定时读取时续订，采集仍由独立进程完成。
            from app.modules.quotes.watch import watch_intraday
            try:
                watch_intraday("stock", symbol)
            except (OSError, ValueError):
                LOGGER.warning("分钟行情订阅失败：%s", symbol)
        payload = _intraday_payload("stock", symbol, full_day=full_day)
        data = payload["data"]
        if not include_preview or data["bars"]:
            return payload
        # 仅在详情页请求且缺少分钟线时读取已发布的报价采样，保留原始时刻，不生成虚构蜡烛。
        from app.modules.quotes.delayed_snapshot_repository import published_previews
        from app.modules.quotes.intraday_repository import previous_close, shanghai_now

        try:
            now = shanghai_now()
            day = date.fromisoformat(data["session_date"])
            points = published_previews(data["market"], day, now, {symbol}, now.isoformat()).get(symbol, [])
            if len(points) >= 2:
                data["previous_close"] = previous_close("stock", symbol, day)
                data["quote_points"] = points
                return _envelope(
                    data, data_mode="delayed", provider="已发布行情快照",
                    source_api="fact_market_delayed_snapshot", as_of=points[-1]["time"],
                    warning="仅有部分时段的采样报价，不提供分钟蜡烛。",
                )
        except Exception:
            LOGGER.warning("读取个股延时报价采样失败：%s", symbol, exc_info=True)
        return payload
    if interval not in {"1D", "1W", "1M", "1Y"}:
        raise HTTPException(status_code=400, detail="历史周期仅支持 1D、1W、1M 和 1Y。")
    selected_adjust = (adjust or os.getenv("STOCK_DEFAULT_ADJUST", "none")).strip().lower()
    if selected_adjust not in {"none", "qfq", "hfq"}:
        raise HTTPException(status_code=400, detail="复权方式仅支持 none、qfq 和 hfq。")
    if range is not None and range not in {"1天", "1个月", "3个月", "1年", "5年", "全部"}:
        raise HTTPException(status_code=400, detail="不支持该历史行情范围。")
    start = _period_start(range) if range else date.today() - timedelta(days=1830)
    try:
        from app.modules.quotes.market_repository import get_bars

        bars = get_bars(symbol, selected_adjust, start)
    except Exception:
        LOGGER.warning("读取 PostgreSQL 个股日 K 失败：%s", symbol)
        bars = []
    if not bars:
        raise HTTPException(status_code=503, detail="数据库中暂时没有该复权方式的历史 K 线。")
    # 当前交易日的日线在收盘后满 15 分钟前不公开，避免日线周期绕过延迟窗口。
    try:
        import exchange_calendars
        from app.modules.quotes.intraday_repository import shanghai_now

        now = shanghai_now()
        current_day = now.date()
        if bars[-1]["time"] == current_day.isoformat():
            calendar = exchange_calendars.get_calendar("XHKG" if symbol.startswith("HKEX:") else "XSHG")
            if not calendar.is_session(current_day.isoformat()):
                bars = [bar for bar in bars if bar["time"] < current_day.isoformat()]
            else:
                close_at = calendar.session_close(current_day.isoformat()).to_pydatetime().astimezone(now.tzinfo)
                if now < close_at + timedelta(minutes=STOCK_QUOTE_DELAY_MINUTES):
                    bars = [bar for bar in bars if bar["time"] < current_day.isoformat()]
    except Exception:
        LOGGER.warning("校验个股日线延迟窗口失败：%s", symbol)
    if not bars:
        raise HTTPException(status_code=503, detail="当前交易日的日线仍在 15 分钟延迟窗口内，暂未发布。")
    payload = _database_payload(bars, {
        "symbol": symbol,
        "interval": interval,
        "adjust": selected_adjust,
        "bars": _aggregate_bars(bars, interval),
    })
    payload["data"]["currency"] = bars[0].get("currency")
    return payload


@router.get("/stocks/{code}")
def stock_detail(code: str, include_close: bool = False) -> dict[str, Any]:
    """返回股票主数据与固定延迟 15 分钟的分钟行情，不回退到实时快照。"""
    exchange, stock_code, symbol = _parse_stock_path(code)
    intraday = _intraday_payload("stock", symbol)
    delayed_bars = (intraday.get("data") or {}).get("bars") or []
    last_bar = delayed_bars[-1] if delayed_bars else None
    try:
        from app.modules.quotes.market_repository import get_quote, get_stock_dimension

        quote = get_quote(symbol)
        dimension = get_stock_dimension(symbol)
    except Exception:
        LOGGER.warning("读取 PostgreSQL 个股资料失败：%s", symbol)
        quote = None
        dimension = None
    static_profile = _read_json(FRONT_DATA_DIRECTORY / "symbols" / f"{exchange}-{stock_code}.json") or {}
    baseline = (intraday.get("data") or {}).get("previous_close")
    price = last_bar.get("close") if last_bar else None
    change = price - baseline if price is not None and baseline not in (None, 0) else None
    change_percent = change / baseline * 100 if change is not None else None
    quote_name = (
        (quote or {}).get("name")
        or (dimension or {}).get("name")
        or static_profile.get("name")
        or stock_code
    )
    currency = (
        (last_bar or {}).get("currency")
        or (quote or {}).get("currency")
        or (dimension or {}).get("currency")
        or static_profile.get("currency")
        or ("HKD" if exchange == "HKEX" else "CNY")
    )
    exchange_name = {"SSE": "上海证券交易所", "SZSE": "深圳证券交易所", "BSE": "北京证券交易所", "HKEX": "香港交易所"}[exchange]
    metadata = {
        "delay_minutes": STOCK_QUOTE_DELAY_MINUTES,
        "delay_seconds": STOCK_QUOTE_DELAY_MINUTES * 60,
        "is_delayed": True,
        "data_mode": "delayed" if last_bar else "unavailable",
        "market_status": (intraday.get("data") or {}).get("market_status"),
        "session_date": (intraday.get("data") or {}).get("session_date"),
        "display_mode": (intraday.get("data") or {}).get("display_mode"),
        "is_trading_day": (intraday.get("data") or {}).get("is_trading_day"),
        "next_open_at": (intraday.get("data") or {}).get("next_open_at"),
    }
    data = {
        "profile": {
            "code": stock_code,
            "symbol": symbol,
            "name": quote_name,
            "market": exchange,
            "exchange": exchange_name,
            "logo_url": _cached_stock_logo(symbol),
            "sector": (dimension or {}).get("sector"),
            "industry": (dimension or {}).get("industry"),
            "currency": currency,
        },
        "quote": {
            "price": price,
            "change": change,
            "change_percent": change_percent,
            "open": delayed_bars[0].get("open") if delayed_bars else None,
            "high": max((bar.get("high") for bar in delayed_bars if bar.get("high") is not None), default=None),
            "low": min((bar.get("low") for bar in delayed_bars if bar.get("low") is not None), default=None),
            "volume": sum((bar.get("volume") or 0) for bar in delayed_bars) if delayed_bars else None,
            "volume_unit": "share",
            "as_of": last_bar.get("time") if last_bar else None,
            **metadata,
        },
        **metadata,
        "fundamentals": {},
    }
    # 无分时记录时单独返回已发布收盘，保持分钟报价和原有响应口径不变。
    if include_close and not last_bar and (quote or dimension):
        from app.modules.quotes.delayed_snapshot_repository import published_stock_close
        from app.modules.quotes.intraday_repository import shanghai_now

        try:
            close = published_stock_close(quote or dimension, shanghai_now())
        except Exception:
            LOGGER.warning("已发布收盘暂不可用：%s", symbol, exc_info=True)
            close = None
        if close:
            data["published_close"] = {
                key: close.get(key) for key in (
                    "price", "change", "change_percent", "as_of", "provider", "source_api", "currency"
                )
            }
    provider = last_bar.get("provider") if last_bar else intraday.get("provider", "本地行情库")
    source_api = last_bar.get("source_api") if last_bar else intraday.get("source_api", "intraday")
    fetched_at = last_bar.get("fetched_at") if last_bar else intraday.get("fetched_at")
    response = _envelope(
        data,
        data_mode="delayed" if last_bar else "unavailable",
        provider=provider or "本地行情库",
        source_api=source_api or "intraday",
        as_of=last_bar.get("time") if last_bar else None,
        fetched_at=fetched_at,
        warning=f"行情固定延迟 {STOCK_QUOTE_DELAY_MINUTES} 分钟发布。" if last_bar else (intraday.get("warning") or "暂无进入 15 分钟发布窗口的分钟行情。"),
    )
    response.update({key: metadata[key] for key in ("delay_minutes", "delay_seconds", "is_delayed")})
    return response


@router.get("/market/logos/{market}/{exchange}/{code}")
def market_logo(market: str, exchange: str, code: str) -> FileResponse:
    """按市场和交易所读取预热到本地的公司图标文件。"""
    from app.modules.instruments.logos import local_logo_file

    cached = local_logo_file(market, exchange, code)
    if cached is None:
        raise HTTPException(status_code=404, detail="本地图标尚未预热。")
    path, mime_type = cached
    return FileResponse(
        path,
        media_type=mime_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/stocks/{code}/logo")
def stock_logo(code: str, background_tasks: BackgroundTasks) -> dict[str, Any]:
    """立即返回本地图标；缓存缺失时加入后台预热队列。"""
    exchange, stock_code, symbol = _parse_stock_path(code)
    cached_logo = _cached_stock_logo(symbol)
    if cached_logo:
        return _envelope(
            {"symbol": symbol, "logo_url": cached_logo},
            data_mode="cached",
            provider="本地证券图标缓存",
            source_api="stock_logo_cache",
            as_of=None,
        )
    from app.modules.instruments.logos import prewarm_stock_logo_background

    background_tasks.add_task(prewarm_stock_logo_background, symbol)
    return _envelope(
        {"symbol": symbol, "logo_url": None, "prewarming": True},
        data_mode="prewarming",
        provider="本地证券图标缓存",
        source_api="stock_logo_cache",
        as_of=None,
        warning="图标正在后台预热，后续请求将直接读取本地文件。",
    )


@router.get("/market/indices/{code}/bars")
def index_bars(
    code: str,
    period: str = Query(default="1天"),
    full_day: bool = False,
) -> dict[str, Any]:
    """一天读取真实分钟数据，其他范围读取指数历史日 K。"""
    normalized = _market_code(code)
    symbol = normalized[2] if normalized else code.upper()
    is_cn_index = symbol in INDEX_CODE_BY_SYMBOL
    is_hk_index = symbol.startswith("HKEX:") and len(symbol) <= 24
    if not is_cn_index and not is_hk_index:
        raise HTTPException(status_code=400, detail="仅支持中国大陆与中国香港指数。")
    if period not in {"1天", "1个月", "3个月", "1年", "5年", "全部"}:
        raise HTTPException(status_code=400, detail="不支持该指数图表周期。")
    payload = _index_period_payload(symbol, period, full_day=full_day)
    return payload
