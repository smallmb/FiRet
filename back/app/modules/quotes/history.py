"""低速补齐指数和股票日线，按数据库覆盖和同步日志断点续跑。"""

import asyncio
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select

from app.platform.database import get_session_factory
from app.modules.instruments.codes import RETIRED_INDICES
from app.modules.quotes.trading_calendar import completed_daily_date
from app.adapters.akshare.market import fetch_index_bars, fetch_stock_bars
from app.modules.quotes.sync import DEFAULT_HONG_KONG_INDEX_SYMBOLS, _tracked_symbols, _write_sync_log
from app.modules.instruments.instrument_model import InstrumentDimension
from app.platform.sync_log_model import SyncLog
from app.modules.instruments.listing_model import SecurityListing
from app.modules.quotes.models import AStockDailyBar, HKStockDailyBar, MainlandIndexDailyBar, HKIndexDailyBar
from app.modules.instruments.exchange_models import AStockDimension, HKStockDimension, MainlandIndexDimension, HKIndexDimension
from app.modules.quotes.market_repository import save_index_bars, save_stock_bars
from app.modules.instruments.codes import INDEX_CODE_BY_SYMBOL
from app.modules.instruments.codes import _stock_currency


def backfill_candidates(limit: int = 2, symbols: list[str] | None = None, *, scope: str = "all") -> list[dict]:
    """优先展示中的指数和股票，再轮转其他有效证券，失败项一天后重试。"""
    if scope not in {"all", "stock", "index"}:
        raise ValueError("invalid market scope")
    now = datetime.now(timezone.utc)
    priority = set(_tracked_symbols())
    main_indices = set(INDEX_CODE_BY_SYMBOL) | set(DEFAULT_HONG_KONG_INDEX_SYMBOLS)
    result = []
    with get_session_factory()() as session:
        attempts = dict(session.execute(select(SyncLog.category, func.max(SyncLog.completed_at)).where(
            SyncLog.category.like("history:%"),
        ).group_by(SyncLog.category)).all())
        listings = dict(session.execute(select(InstrumentDimension.symbol, SecurityListing.listing_date).join(
            SecurityListing, SecurityListing.instrument_id == InstrumentDimension.instrument_id,
        ).where(SecurityListing.listing_date.is_not(None))).all())
        for kind, dimension, daily in (
            ("index", MainlandIndexDimension, MainlandIndexDailyBar),
            ("index", HKIndexDimension, HKIndexDailyBar),
            ("stock", AStockDimension, AStockDailyBar),
            ("stock", HKStockDimension, HKStockDailyBar),
        ):
            if scope != "all" and kind != scope:
                continue
            # 每种市场和复权口径独立读取，已有行情按交易日向前延伸。
            coverage = select(daily.symbol, func.min(daily.trade_date).label("first_day"))
            if kind == "stock":
                coverage = coverage.where(daily.adjust_mode == "none")
            coverage = coverage.group_by(daily.symbol).subquery()
            query = select(dimension.symbol, coverage.c.first_day).outerjoin(
                coverage, coverage.c.symbol == dimension.symbol,
            )
            if kind == "stock":
                query = query.where(dimension.is_active.is_(True))
            for symbol, first_day in session.execute(query):
                if symbol in RETIRED_INDICES:
                    continue
                if symbols is not None and symbol not in symbols:
                    continue
                last_attempt = attempts.get(f"history:{symbol}")
                if last_attempt and now - last_attempt < timedelta(days=1):
                    continue
                end = min(first_day - timedelta(days=1), completed_daily_date(symbol, now)) if first_day else completed_daily_date(symbol, now)
                floor = max(date(1990, 1, 1), listings.get(symbol, date(1990, 1, 1)))
                if end < floor:
                    continue
                start = max(floor, end - timedelta(days=365))
                result.append({
                    "symbol": symbol, "kind": kind, "start": start, "end": end,
                    "priority": 0 if symbol in main_indices else 1 if symbol in priority else 2,
                    "last_attempt": last_attempt or datetime.min.replace(tzinfo=timezone.utc),
                })
    return sorted(result, key=lambda item: (item["priority"], item["last_attempt"], item["symbol"]))[:limit]


async def sync_history_backfill(limit: int = 2, symbols: list[str] | None = None, *, scope: str = "all") -> dict[str, int]:
    """每轮串行补最多两个证券的一年历史，超时或缺源记失败，日后重试。"""
    result = {"attempted": 0, "rows": 0}
    for item in backfill_candidates(limit, symbols, scope=scope):
        symbol = item["symbol"]
        started = datetime.now(timezone.utc)
        result["attempted"] += 1
        try:
            market, code = symbol.split(":", 1)
            async with asyncio.timeout(60):
                if item["kind"] == "index":
                    provider, api, bars = await fetch_index_bars(
                        code, item["start"], item["end"], "HKEX" if market == "HKEX" else "CN",
                    )
                else:
                    provider, api, bars = await fetch_stock_bars(market, code, "", item["start"], item["end"])
            bars = [bar for bar in bars if item["start"].isoformat() <= str(bar["time"])[:10] <= item["end"].isoformat()]
            if not bars:
                raise RuntimeError("来源在请求历史区间无数据")
            if item["kind"] == "index":
                count = save_index_bars(symbol, bars, currency="HKD" if market == "HKEX" else "CNY",
                                        provider=f"AKShare · {provider}", source_api=api)
            else:
                count = save_stock_bars(symbol, bars, adjust_mode="none", currency=_stock_currency(market, code),
                                        provider=f"AKShare · {provider}", source_api=api)
            result["rows"] += count
            _write_sync_log(f"history:{symbol}", "success", started, count,
                            f"{item['start']}..{item['end']} · {provider}")
        except Exception as error:
            # 空结果和接口失败都保留真实原因，不据此判定退市或补造行情。
            _write_sync_log(f"history:{symbol}", "failed", started, 0,
                            f"{item['start']}..{item['end']} · {type(error).__name__}: {error}")
    return result
