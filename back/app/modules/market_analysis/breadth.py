"""按 TradingView 公开公式计算广度，缺失历史保留覆盖率而不套用旧快照。"""

import asyncio
import calendar
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import httpx

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert

from app.platform.database import get_session_factory
from app.modules.quotes.trading_calendar import session_context, _calendar
from app.modules.quotes.models import AStockDailyBar
from app.modules.quotes.recent_history import sync_recent_stock_history
from app.adapters.akshare.timestamped_quotes import fetch_timestamped_quotes
from app.modules.quotes.sync import _write_sync_log
from app.modules.market_analysis.breadth_model import MarketBreadthSnapshot
from app.modules.instruments.instrument_model import InstrumentDimension
from app.modules.quotes.intraday_repository import shanghai_now
from app.modules.quotes.market_repository import get_quotes, get_indices, get_index_bars


def months_before(day: date, months: int) -> date:
    """以自然月回看，月底日期取目标月最后一天。"""
    total = day.year * 12 + day.month - 1 - months
    year, month = divmod(total, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def history_statistics(market: str, day: date) -> dict[str, dict]:
    """由 PostgreSQL 聚合近一年历史，返回每只股票的窗口统计。"""
    table = "fact_hk_stock_daily_bar" if market == "HKEX" else "fact_a_stock_daily_bar"
    sql = f"""
    WITH history AS (
      SELECT symbol, trade_date, high, low, close,
             row_number() OVER (PARTITION BY symbol ORDER BY trade_date DESC) rn
      FROM {table}
      WHERE adjust_mode = 'none' AND trade_date < :day AND trade_date >= :earliest
    )
    SELECT symbol, count(*) history_size, max(trade_date) history_as_of,
      min(trade_date) history_start,
      sum(close) FILTER (WHERE rn <= 19) sum19,
      sum(close) FILTER (WHERE rn <= 49) sum49,
      sum(close) FILTER (WHERE rn <= 199) sum199,
      count(*) FILTER (WHERE trade_date >= :sma19_start) count19,
      count(*) FILTER (WHERE trade_date >= :sma49_start) count49,
      count(*) FILTER (WHERE trade_date >= :sma199_start) count199,
      count(*) FILTER (WHERE trade_date >= :week) count_week,
      count(*) FILTER (WHERE trade_date >= :month) count_month,
      count(*) FILTER (WHERE trade_date >= :quarter) count_quarter,
      count(*) FILTER (WHERE trade_date >= :year) count_year,
      (array_agg(close ORDER BY trade_date DESC) FILTER (WHERE trade_date <= :month))[1] month_close,
      (array_agg(close ORDER BY trade_date DESC) FILTER (WHERE trade_date <= :quarter))[1] quarter_close,
      max(high) FILTER (WHERE trade_date >= :week) high_week,
      min(low) FILTER (WHERE trade_date >= :week) low_week,
      max(high) FILTER (WHERE trade_date >= :month) high_month,
      min(low) FILTER (WHERE trade_date >= :month) low_month,
      max(high) FILTER (WHERE trade_date >= :quarter) high_quarter,
      min(low) FILTER (WHERE trade_date >= :quarter) low_quarter,
      max(high) FILTER (WHERE trade_date >= :year) high_year,
      min(low) FILTER (WHERE trade_date >= :year) low_year
    FROM history GROUP BY symbol
    """
    parameters = {"day": day, "earliest": day - timedelta(days=550), "week": day - timedelta(days=7),
                  "month": months_before(day, 1), "quarter": months_before(day, 3), "year": months_before(day, 12)}
    sessions = _calendar(market).sessions_in_range(day - timedelta(days=550), day - timedelta(days=1))
    for count in (19, 49, 199):
        parameters[f'sma{count}_start'] = sessions[-count].date()
    with get_session_factory()() as session:
        session.execute(text("SET LOCAL statement_timeout = '60000'"))
        rows = session.execute(text(sql), parameters).mappings().all()
    expected = {f'expected_count_{key}': sum(session.date() >= parameters[key] for session in sessions)
                for key in ('week','month','quarter','year')}
    return {row["symbol"]: {**{key: float(value) if isinstance(value, Decimal) else value
                           for key, value in row.items()}, **expected, 'required_as_of':sessions[-1].date()} for row in rows}


def calculate_breadth(quotes: list[dict], history: dict[str, dict], benchmark: dict, day: date) -> dict:
    """涨跌含平盘规则、均线、新高新低和跑赢基准公式对应官方说明。"""
    quotes = [quote for quote in quotes if quote.get("price") is not None and quote["price"] > 0]
    if not quotes:
        raise ValueError("没有可计算的股票报价")
    advances = sum(quote["change"] > 0 for quote in quotes)
    declines = len(quotes) - advances
    volume_up = sum(quote.get("volume") or 0 for quote in quotes if quote["change"] > 0)
    volume_down = sum(quote.get("volume") or 0 for quote in quotes if quote["change"] <= 0)
    metrics = {
        "advancers_count": advances, "decliners_count": declines, "net_advances": advances - declines,
        "ad_ratio": advances / declines if declines else None,
        "up_volume": volume_up, "down_volume": volume_down,
    }
    coverage = {}
    for window in (20, 50, 200):
        eligible = [quote for quote in quotes if history.get(quote["symbol"], {}).get(f"count{window - 1}", 0) == window - 1]
        above = sum(quote["price"] > (history[quote["symbol"]][f"sum{window - 1}"] + quote["price"]) / window for quote in eligible)
        metrics[f"pct_above_sma{window}"] = above / len(eligible) * 100 if eligible else None
        coverage[f"sma{window}"] = len(eligible)

    chart = []
    for label, key, cutoff in (
        ("1周", "week", day - timedelta(days=7)), ("1个月", "month", months_before(day, 1)),
        ("3个月", "quarter", months_before(day, 3)), ("1年", "year", months_before(day, 12)),
    ):
        eligible = []
        for quote in quotes:
            stats = history.get(quote["symbol"], {})
            high, low = quote.get("high"), quote.get("low")
            if (stats.get("history_start") and stats["history_start"] <= cutoff
                    and stats.get(f'count_{key}') == stats.get(f'expected_count_{key}')
                    and stats.get(f"high_{key}") is not None and stats.get(f"low_{key}") is not None
                    and high is not None and low is not None and 0 < low <= quote["price"] <= high):
                eligible.append(quote)
        highs = sum(quote["high"] >= history[quote["symbol"]][f"high_{key}"] for quote in eligible)
        lows = sum(quote["low"] <= history[quote["symbol"]][f"low_{key}"] for quote in eligible)
        chart.append({"label": label, "newHigh": highs if eligible else None, "newLow": lows if eligible else None,
                      "highLowPercent": (highs - lows) / len(eligible) * 100 if eligible else None,
                      "eligible": len(eligible), "total": len(quotes)})

    for key, days in (("month", 20), ("quarter", 63)):
        baseline = benchmark.get(f"{key}_close")
        eligible = [quote for quote in quotes if (history.get(quote["symbol"], {}).get(f"{key}_close") or 0) > 0
                    and history[quote['symbol']].get('history_as_of') == history[quote['symbol']].get('required_as_of', history[quote['symbol']].get('history_as_of'))]
        benchmark_return = (benchmark["price"] / baseline - 1) * 100 if baseline and benchmark.get("price") else None
        returns = [(quote["price"] / history[quote["symbol"]][f"{key}_close"] - 1) * 100 for quote in eligible]
        metrics[f"pct_outperforming_benchmark_{days}d"] = (
            sum(value > benchmark_return for value in returns) / len(returns) * 100
            if returns and benchmark_return is not None else None)
        coverage[f"outperform_{days}d"] = len(returns)
        if key == "month":
            metrics["equal_weight_vs_benchmark_spread_21d"] = (
                sum(returns) / len(returns) - benchmark_return if returns and benchmark_return is not None else None)
    latest_history = max((row["history_as_of"] for row in history.values()), default=None)
    return {"metrics": metrics, "chart": chart, "coverage": coverage, "sample_size": len(quotes),
            "daily_as_of": latest_history.isoformat() if latest_history else None, "session_date": day.isoformat(),
            "adjust_mode": "none", "benchmark_symbol": benchmark["symbol"],
            "benchmark_name": benchmark["name"]}


async def refresh_breadth_quotes(market: str, quotes: list[dict]) -> list[dict]:
    """A 股批量补齐本组件所需的当前高低价，只参与广度计算，不改卡片的报价时点。"""
    if market != "CN":
        return quotes
    semaphore = asyncio.Semaphore(4)

    async def fetch_batch(symbols):
        async with semaphore:
            try:
                groups = await fetch_timestamped_quotes(symbols, client=client)
                return [{**row, "provider": provider} for provider, _api, rows in groups for row in rows]
            except Exception:
                return []

    symbols = [quote["symbol"] for quote in quotes]
    async with httpx.AsyncClient(timeout=8, headers={"Referer": "https://finance.sina.com.cn"}) as client:
        tasks = [asyncio.create_task(fetch_batch(symbols[index:index + 100])) for index in range(0, len(symbols), 100)]
        done, pending = await asyncio.wait(tasks, timeout=150)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
    updates = {row["symbol"]: row for task in done if not task.exception() for row in task.result()}
    # 未刷新成功的旧报价不混入当前截面，避免跨日价格和不同成交量单位污染结果。
    return [{**quote, **updates[quote["symbol"]]} for quote in quotes if quote["symbol"] in updates]


async def sync_market_breadth(market_filter: str | None = None) -> dict[str, int]:
    """按指定市场计算广度快照；网络或历史计算失败时保留最近成功结果。"""
    result = {}
    markets = (("CN", "SSE:000001", "上证综合指数"), ("HKEX", "HKEX:HSI", "恒生指数"))
    if market_filter:
        markets = tuple(item for item in markets if item[0] == market_filter)
    for market, symbol, name in markets:
        started = datetime.now(timezone.utc)
        try:
            from app.modules.quotes.delayed_snapshot_repository import market_rows
            with get_session_factory()() as session:
                excluded = set(session.scalars(select(InstrumentDimension.symbol).where(
                    (InstrumentDimension.is_active.is_(False)) |
                    InstrumentDimension.security_kind.in_(("etf","leveraged","index")))).all())
            currency = "HKD" if market == "HKEX" else "CNY"
            universe = [row for row in get_quotes(market)
                        if row["symbol"] not in excluded and row.get("currency") == currency]
            day, quotes, meta = market_rows(universe, market, shanghai_now())
            quotes = [q for q in quotes if q['symbol'] not in excluded and q.get('currency') == currency]
            if not quotes:
                raise ValueError("no completed-session quotes")
            history = history_statistics(market, day)
            bars = get_index_bars(symbol, day - timedelta(days=550))
            current = next((bar for bar in reversed(bars) if str(bar["time"])[:10] == day.isoformat()), {})
            benchmark = {"symbol": symbol, "name": name, "price": current.get("close")}
            if meta["snapshot_mode"]=="intraday_delayed":
                # Use a timestamped index minute no newer than the published stock cohort.
                table="fact_hk_index_intraday_bar" if market=="HKEX" else "fact_mainland_index_intraday_bar"
                stamp=datetime.fromisoformat(meta["quote_as_of"])
                with get_session_factory()() as session:
                    value=session.execute(text(f"""SELECT close FROM {table} WHERE symbol=:symbol AND trade_date=:day
                         AND bar_time<=:stamp AND bar_time>=:earliest ORDER BY bar_time DESC LIMIT 1"""),
                         dict(symbol=symbol,day=day,stamp=stamp,earliest=stamp-timedelta(minutes=5))).scalar()
                benchmark["price"]=float(value) if value is not None else None
            for key, months in (("month", 1), ("quarter", 3)):
                candidates = [bar for bar in bars if str(bar["time"])[:10] <= months_before(day, months).isoformat()]
                benchmark[f"{key}_close"] = candidates[-1]["close"] if candidates else None
            data = calculate_breadth(quotes, history, benchmark, day)
            data.update(meta)
            data["universe_size"] = max(len(universe),len(quotes))
            data["quote_as_of"] = max((str(row.get("as_of", "")) for row in quotes), default=None)
            now = datetime.now(timezone.utc)
            data["computed_at"] = now.isoformat()
            data["quote_sources"] = sorted({str(row.get("provider", "")).replace("AKShare · ", "") for row in quotes})
            with get_session_factory()() as session, session.begin():
                statement = insert(MarketBreadthSnapshot).values(market=market, payload=data, computed_at=now)
                session.execute(statement.on_conflict_do_update(
                    index_elements=["market"], set_={"payload": statement.excluded.payload, "computed_at": now},
                ))
            if market == "CN" and meta["snapshot_mode"]=="close":
                from app.modules.classification.constituents import compute_index_breadth
                try:
                    compute_index_breadth(day, quotes, history)
                except Exception as exc:
                    _write_sync_log("index_breadth","failed",started,0,str(exc)[:200])
            result[market] = data["sample_size"]
            partial = data["sample_size"] < data["universe_size"]
            detail = f"coverage={data['sample_size']}/{data['universe_size']} quote_as_of={data.get('quote_as_of')}"
            _write_sync_log(f"breadth:{market}", "partial" if partial else "success", started,
                            data["sample_size"], detail if partial else None)
        except Exception as error:
            result[market] = 0
            _write_sync_log(f"breadth:{market}", "failed", started, 0, str(error))
    return result
