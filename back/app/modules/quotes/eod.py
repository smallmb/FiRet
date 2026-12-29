"""Stock-only completed-session snapshots and latest-day catch-up.

No intraday full-market quote polling. Undated snapshots are not certified as
a closing-session quote. Historical backfill and latest-day catch-up are separate.
"""
from __future__ import annotations
import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from app.platform.database import get_session_factory
from app.modules.quotes.trading_calendar import SHANGHAI, completed_daily_date, session_close_at, _calendar
from app.adapters.akshare.market import fetch_quotes
from app.modules.quotes.sync import _run_collection, _sync_stock_history
from app.platform.sync_log_model import SyncLog
from app.modules.instruments.exchange_models import AStockDimension, HKStockDimension
from app.modules.quotes.models import AStockDailyBar, HKStockDailyBar
from app.modules.quotes.market_repository import save_quotes, fill_stock_daily_from_snapshots


def completed_snapshot_rows(rows, target, now):
    cutoff = now.astimezone(SHANGHAI) - timedelta(minutes=15)
    result = []
    for row in rows:
        stamp = row.get("as_of")
        if not stamp:
            continue
        try:
            moment = datetime.fromisoformat(str(stamp))
        except (ValueError, TypeError):
            continue
        moment = moment.replace(tzinfo=SHANGHAI) if moment.tzinfo is None else moment.astimezone(SHANGHAI)
        if moment.date() != target or moment > cutoff:
            continue
        result.append(row)
    return result


_BATCH_CURSORS = {}
_BATCH_SYMBOLS = {}


def closing_snapshots(rows, target, now):
    """Only accept explicitly dated post-close prices; no inferred timestamps."""
    candidates = completed_snapshot_rows(rows,target,now)
    result = []
    for row in candidates:
        moment = datetime.fromisoformat(str(row["as_of"]))
        moment = moment.replace(tzinfo=SHANGHAI) if moment.tzinfo is None else moment.astimezone(SHANGHAI)
        if moment >= session_close_at(row["symbol"],target.isoformat()):
            result.append(row)
    return result


async def sync_eod_stock_quotes(market: str, *, now=None, batches=10):
    """每分钟顺序补采最多一千只收盘报价，并在扫完后重查缺口继续补齐。"""
    from app.adapters.akshare.timestamped_quotes import fetch_timestamped_quotes
    if market not in ("CN", "HKEX") or not 1 <= batches <= 10:
        raise ValueError("invalid stock market or batch count")
    now = now or datetime.now(timezone.utc)
    symbol = "HKEX:00700" if market == "HKEX" else "SSE:600519"
    target = completed_daily_date(symbol, now)
    # Do not poll during open sessions or relabel a previous trading day.
    if target != now.astimezone(SHANGHAI).date():
        return {"requested":0,"quotes":0,"daily":0}
    model = HKStockDimension if market == "HKEX" else AStockDimension
    with get_session_factory()() as session:
        symbols = list(session.scalars(select(model.symbol).where(model.is_active.is_(True)).order_by(model.symbol)))
    if not symbols:
        return {"requested":0,"quotes":0,"daily":0}
    key = (market,target)
    def missing_symbols():
        """从最新报价事实重算本交易日尚无有效收盘时间戳的证券。"""
        from app.modules.quotes.market_repository import get_quotes
        completed = {row["symbol"] for row in closing_snapshots(get_quotes(market),target,now)}
        return [value for value in symbols if value not in completed]

    if key not in _BATCH_SYMBOLS:
        _BATCH_SYMBOLS.clear() if len(_BATCH_SYMBOLS)>4 else None
        _BATCH_SYMBOLS[key] = missing_symbols()
        _BATCH_CURSORS[key] = 0
    symbols = _BATCH_SYMBOLS[key]
    start = _BATCH_CURSORS.get(key,0)
    # 每轮扫完后重新读取已入库报价，避免失败证券被永久留在本轮游标之后。
    if start >= len(symbols):
        symbols = missing_symbols()
        _BATCH_SYMBOLS[key] = symbols
        _BATCH_CURSORS[key] = 0
        start = 0
    if not symbols:
        _BATCH_SYMBOLS.pop(key, None)
        _BATCH_CURSORS.pop(key, None)
        return {"requested":0,"quotes":0,"daily":0,"remaining":0,"complete":True}
    selected = symbols[start:start+batches*100]
    result = {"requested":0,"quotes":0,"daily":0}
    for offset in range(0,len(selected),100):
        batch = selected[offset:offset+100]
        started = datetime.now(timezone.utc)
        result["requested"] += len(batch)
        count = daily = 0
        try:
            groups = await fetch_timestamped_quotes(batch)
            for provider,api,rows in groups:
                valid = closing_snapshots(rows,target,datetime.now(timezone.utc))
                if valid:
                    count += save_quotes(valid,provider,"timestamped_eod")
                    daily += fill_stock_daily_from_snapshots(valid,provider,"timestamped_eod")
            from app.modules.quotes.sync import _write_sync_log
            _write_sync_log("eod_stocks:"+market,"success" if count == len(batch) else "partial",
                            started,count,f"requested={len(batch)} daily_inserted={daily}")
        except Exception as error:
            from app.modules.quotes.sync import _write_sync_log
            _write_sync_log("eod_stocks:"+market,"failed",started,0,type(error).__name__)
        result["quotes"] += count
        result["daily"] += daily
        _BATCH_CURSORS[key] = start+offset+len(batch)
        await asyncio.sleep(1.5)
    result["remaining"] = max(0,len(symbols)-(start+len(selected)))
    result["complete"] = result["remaining"] == 0 and result["quotes"] == len(selected)
    return result


def recent_sessions(symbol, now):
    """只选最近三个已结算交易日，跨周末和休市日时按交易所日历回溯。"""
    target = completed_daily_date(symbol, now)
    calendar = _calendar("HKEX" if symbol.startswith("HKEX:") else "CN")
    days = [target]
    for _ in range(2):
        days.append(calendar.previous_session(days[-1].isoformat()).date())
    return days


def latest_candidates(*, per_market=20, now=None):
    """对近期交易日逐日核对，避免最新日已齐但中间仍有缺口。"""
    if not 1 <= per_market <= 20:
        raise ValueError("invalid catch-up batch size")
    now = now or datetime.now(timezone.utc)
    output = []
    with get_session_factory()() as session:
        for dimension, daily, representative in (
            (AStockDimension, AStockDailyBar, "SSE:600519"),
            (HKStockDimension, HKStockDailyBar, "HKEX:00700"),
        ):
            days = recent_sessions(representative, now)
            # 走证券、交易日、复权方式联合索引，避免每分钟全表扫描多年历史。
            coverage = select(func.count()).where(
                daily.symbol == dimension.symbol, daily.adjust_mode == "none", daily.trade_date.in_(days),
            ).scalar_subquery()
            # 用已有同步记录轮转，停牌或持续失败的标的不会一直占用首批名额。
            attempts = select(SyncLog.category, func.max(SyncLog.started_at).label("stamp")).where(
                SyncLog.category.like("bars:%:none"), SyncLog.started_at > now - timedelta(days=3),
            ).group_by(SyncLog.category).subquery()
            query = select(dimension.symbol).outerjoin(
                attempts, attempts.c.category == func.concat("bars:", dimension.symbol, ":none"),
            ).where(
                dimension.is_active.is_(True),
                coverage < len(days),
                attempts.c.stamp.is_(None) | (attempts.c.stamp < now - timedelta(minutes=15)),
            ).order_by(attempts.c.stamp.asc().nullsfirst(), dimension.symbol).limit(per_market)
            output.extend(session.scalars(query).all())
    return output


async def sync_latest_stock_days(*, per_market=20):
    """限速补采近期日线，给订阅和盘中分钟采集留出并发额度。"""
    now = datetime.now(timezone.utc)
    symbols = latest_candidates(per_market=per_market, now=now)
    slots = asyncio.Semaphore(1 if per_market <= 2 else 2)

    async def collect(symbol):
        async with slots:
            from app.modules.quotes.recovery import recovery_enabled
            if not recovery_enabled():
                return 0
            return await _sync_stock_history(symbol, "none", 1, recovery_start=recent_sessions(symbol, now)[-1])

    rows = await asyncio.gather(*(collect(symbol) for symbol in symbols))
    return {"attempted": len(symbols), "rows": sum(rows)}
