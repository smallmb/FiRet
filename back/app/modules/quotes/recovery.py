"""股票和指数启动恢复。各采集进程单独排队，沿用数据库中的采集记录续跑。"""
import asyncio
from collections import deque
from datetime import datetime, timedelta, timezone
from itertools import zip_longest
from pathlib import Path

from sqlalchemy import func, select

from app.adapters.akshare.intraday import fetch_intraday
from app.modules.instruments.exchange_models import AStockDimension, HKStockDimension
from app.modules.quotes.intraday import primary_index_symbols
from app.modules.quotes.intraday_repository import SHANGHAI, save_intraday_bars, shanghai_now
from app.modules.quotes.retention import session_cutoff
from app.modules.quotes.session_selection import STOCK_QUOTE_DELAY_MINUTES
from app.modules.quotes.sync import _tracked_symbols, _write_sync_log
from app.modules.quotes.watch import watched_symbols
from app.platform.database import get_session_factory
from app.platform.sync_log_model import SyncLog

# 缺省开启，使用项目运行目录跨进程共享设置，重启也保留用户选择。
DISABLED_FILE = Path(__file__).resolve().parents[3] / "var" / "market-recovery.disabled"


def recovery_enabled() -> bool:
    return not DISABLED_FILE.exists()


def set_recovery(enabled: bool) -> None:
    if enabled:
        DISABLED_FILE.unlink(missing_ok=True)
    else:
        DISABLED_FILE.parent.mkdir(parents=True, exist_ok=True)
        DISABLED_FILE.touch()


def stock_queue() -> list[str]:
    """正在浏览、近期采集过的股票优先，其余按上次补采时间轮转，两个市场交替。"""
    now = datetime.now(timezone.utc)
    with get_session_factory()() as session:
        recent = session.scalars(select(SyncLog.category).where(
            SyncLog.category.like("minute:%"), SyncLog.started_at >= now - timedelta(days=7),
        ).group_by(SyncLog.category).order_by(func.max(SyncLog.started_at).desc()))
        priority = [*watched_symbols("stock"), *(key.split(":", 1)[1] for key in recent), *_tracked_symbols()]
        attempts = dict(session.execute(select(SyncLog.category, func.max(SyncLog.started_at)).where(
            SyncLog.category.like("recover:stock:%")
        ).group_by(SyncLog.category)).all())
        markets = []
        for model in (AStockDimension, HKStockDimension):
            symbols = session.scalars(select(model.symbol).where(model.is_active.is_(True))).all()
            markets.append(sorted(symbols, key=lambda s: (
                attempts.get("recover:stock:" + s, datetime.min.replace(tzinfo=timezone.utc)), s,
            )))
    active = set(markets[0]) | set(markets[1])
    ordered = [s for pair in zip_longest(*markets) for s in pair if s]
    return list(dict.fromkeys(s for s in priority + ordered if s in active))


def released_bars(kind, symbol, bars, now):
    """按真实交易日窗口和发布时间过滤，午休与无效价格由适配器清理。"""
    market = "HKEX" if symbol.startswith("HKEX:") else "CN"
    days = {session_cutoff(market, now, n) for n in (1, 2, 3)}
    until = now - timedelta(minutes=STOCK_QUOTE_DELAY_MINUTES) if kind == "stock" else now
    result = []
    for bar in bars:
        moment = datetime.fromisoformat(bar["time"]).astimezone(SHANGHAI)
        if moment.date() in days and moment <= until:
            result.append(bar)
    return result


async def recover_minutes(kind: str, symbol: str) -> int | None:
    """一次读取主源可用窗口，失败返回空值供队列延后重试。"""
    started = datetime.now(timezone.utc)
    category = f"recover:{kind}:{symbol}"
    try:
        provider, api, bars = await fetch_intraday(kind, symbol)
        allowed = released_bars(kind, symbol, bars, shanghai_now())
        count = save_intraday_bars(kind, symbol, allowed, provider, api, missing_only=True)
        days = sorted({bar["time"][:10] for bar in allowed})
        _write_sync_log(category, "success" if days else "empty", started, count,
                        f"{provider} 返回交易日 {','.join(days)}，可用 {len(allowed)} 条")
        return count if days else None
    except Exception as exc:
        detail = str(exc) if str(exc).startswith("AKShare 请求失败：") else type(exc).__name__
        _write_sync_log(category, "failed", started, 0, detail)
        return None


async def recover_index_days(years: int):
    """检查两地主要指数最近三个已结算交易日，连同中间漏采的日期一并补入。"""
    from app.modules.quotes.eod import recent_sessions
    from app.modules.quotes.market_repository import get_index_bars
    from app.modules.quotes.sync import _sync_index_history

    now = shanghai_now()
    for symbol in primary_index_symbols():
        if not recovery_enabled():
            return
        dates = recent_sessions(symbol, now)
        existing = {bar["time"][:10] for bar in get_index_bars(symbol, dates[-1])}
        if any(day.isoformat() not in existing for day in dates):
            await _sync_index_history(symbol, years, recovery_start=dates[-1])


class MinuteRecovery:
    """每轮最多处理两个标的，不占用常规任务的调度锁。"""

    def __init__(self, scope: str):
        self.scope = scope
        self.queue = deque()
        self.initialized = False

    async def run_batch(self):
        if not recovery_enabled():
            self.initialized = False
            self.queue.clear()
            return
        if not self.initialized:
            indices = primary_index_symbols() if self.scope != "stock" else []
            stocks = stock_queue() if self.scope != "index" else []
            self.queue.extend(("index", s, 0) for s in indices)
            self.queue.extend(("stock", s, 0) for s in stocks)
            self.initialized = True
        batch = [self.queue.popleft() for _ in range(min(2, len(self.queue)))]
        results = await asyncio.gather(*(recover_minutes(k, s) for k, s, _ in batch))
        for (kind, symbol, attempt), count in zip(batch, results):
            if count is None and attempt < 2:
                self.queue.insert(min(6, len(self.queue)), (kind, symbol, attempt + 1))
