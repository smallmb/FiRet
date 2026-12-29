"""独立采集分钟行情并记录同步结果，Web 请求只读数据库。"""

import asyncio
import logging
from datetime import datetime, timedelta
from threading import Lock
from zoneinfo import ZoneInfo

from app.adapters.akshare.intraday import fetch_intraday
from app.adapters.akshare.tencent_hk import HK_TIMELINE_INDICES
from app.modules.quotes.sync import _tracked_symbols, _write_sync_log, _run_collection
from app.adapters.akshare.market import fetch_indices, fetch_quotes
from app.modules.quotes.market_repository import save_indices, save_quotes
from app.modules.quotes.intraday_repository import save_intraday_bars
from app.modules.quotes.intraday_repository import SHANGHAI, shanghai_now
from app.modules.quotes.watch import watched_symbols
from app.modules.quotes.trading_calendar import collection_window, observed_quote_age, session_context
from app.modules.instruments.codes import INDEX_CODE_BY_SYMBOL
from app.modules.quotes.session_selection import STOCK_QUOTE_DELAY_MINUTES
from app.modules.instruments.codes import _market_code

LOGGER = logging.getLogger("intraday_sync")
_rotation_lock = Lock()
_rotation_cursor = 0
_index_attempt_at = {}


def rotate_symbols(symbols: list[str], *, limit: int = 4) -> list[str]:
    """Round-robin across the stable watch set rather than starving its tail."""
    global _rotation_cursor
    if not symbols:
        return []
    ordered = sorted(set(symbols))
    with _rotation_lock:
        start = _rotation_cursor % len(ordered)
        batch = (ordered[start:] + ordered[:start])[:limit]
        _rotation_cursor = (start + len(batch)) % len(ordered)
    return batch


async def sync_timestamped_stock_quotes() -> dict[str, int]:
    """为赢家输家、社区趋势和正在查看的 A 股补齐成对的报价与交易时点。"""
    from app.modules.quotes.trading_calendar import quote_market_status
    from app.adapters.akshare.timestamped_quotes import fetch_timestamped_quotes
    from app.modules.market_analysis.community import get_community_trends

    if quote_market_status("SSE:600519", shanghai_now()) != "open":
        return {"rows": 0}
    mover_symbols = []
    try:
        # 复用最新数据库截面挑出两侧各六只，时间戳继续由真实行情源提供。
        from app.modules.quotes.market_repository import get_quotes

        # 与 TradingView 中国涨跌榜保持同一交易所范围，北交所证券不进入该榜单。
        snapshot = [item for item in get_quotes("CN") if item.get("market") in {"SSE", "SZSE"}]
        mover_symbols = [
            item["symbol"] for item in sorted(
                (item for item in snapshot if item["change_percent"] > 0),
                key=lambda item: item["change_percent"], reverse=True,
            )[:6]
        ]
        mover_symbols.extend(
            item["symbol"] for item in sorted(
                (item for item in snapshot if item["change_percent"] < 0),
                key=lambda item: item["change_percent"],
            )[:6]
        )
    except Exception:
        LOGGER.warning("读取市场赢家输家名单失败，带时点刷新继续使用社区趋势和订阅股票。")
    symbols = list(dict.fromkeys([
        *mover_symbols, *(item["symbol"] for item in get_community_trends("CN")), *watched_symbols(),
    ]))
    symbols = [symbol for symbol in symbols if symbol.startswith(("SSE:", "SZSE:", "BSE:")) and symbol not in INDEX_CODE_BY_SYMBOL][:100]
    started = datetime.now(ZoneInfo("UTC"))
    try:
        groups = await fetch_timestamped_quotes(symbols)
        count = sum(save_quotes(rows, provider, api) for provider, api, rows in groups)
        _write_sync_log("timestamped_stocks:CN", "success" if count == len(symbols) else "partial",
                        started, count, f"请求 {len(symbols)} 只，返回 {count} 只")
        return {"rows": count}
    except Exception as error:
        _write_sync_log("timestamped_stocks:CN", "failed", started, 0, str(error))
        LOGGER.warning("带交易时点的 A 股报价刷新失败：%s", type(error).__name__)
        return {"rows": 0}


async def sync_stock_quotes() -> dict[str, int]:
    """在两地各自的交易时段刷新整组股票报价，未打开页面的股票也能更新。"""
    async def collect(market: str, symbol: str) -> int:
        if not trading_window(symbol):
            return 0
        try:
            async with asyncio.timeout(245):
                rows = await _run_collection(f"live_stocks:{market}", lambda: fetch_quotes(market), save_quotes)
                return len(rows)
        except TimeoutError:
            LOGGER.warning("股票整组报价刷新超时：%s", market)
            return 0
    cn, hk = await asyncio.gather(collect("CN", "SSE:600519"), collect("HKEX", "HKEX:00700"))
    return {"CN": cn, "HKEX": hk}


async def sync_index_quotes() -> dict[str, int]:
    """独立刷新整组指数现货，分钟源缺失的品种也不依赖卡片选中才更新。"""
    async def collect(market: str, symbol: str) -> int:
        if not trading_window(symbol):
            return 0
        try:
            async with asyncio.timeout(25):
                rows = await _run_collection(f"live_indices:{market}", lambda: fetch_indices(market), save_indices)
                return len(rows)
        except TimeoutError:
            LOGGER.warning("指数现货刷新超时：%s", market)
            return 0
    cn, hk = await asyncio.gather(collect("CN", "SSE:000001"), collect("HKEX", "HKEX:00700"))
    return {"CN": cn, "HKEX": hk}


def trading_window(symbol: str | None = None, now: datetime | None = None) -> bool:
    """两地分别处理节假日、午休与半日市，不在休市日空跑。"""
    now = now or shanghai_now()
    if symbol:
        return collection_window(symbol, now)
    return collection_window("SSE:000001", now) or collection_window("HKEX:00700", now)


def delayed_stock_window(symbol: str | None = None, now: datetime | None = None) -> bool:
    source_time = (now or shanghai_now()) - timedelta(minutes=STOCK_QUOTE_DELAY_MINUTES)
    return trading_window(symbol, source_time)


def primary_index_symbols():
    return list(dict.fromkeys([*INDEX_CODE_BY_SYMBOL, *sorted(HK_TIMELINE_INDICES)]))


def due_primary_indices(now):
    """Poll each open market independently; retry incomplete closing sessions."""
    from app.modules.quotes.trading_calendar import session_close_at, _calendar
    from app.modules.quotes.intraday_repository import get_intraday_bars
    result=[]
    for symbol in primary_index_symbols():
        if trading_window(symbol, now):
            result.append(symbol)
            continue
        context=session_context(symbol, now)
        if not context["is_trading_day"] or context["session_date"]!=now.astimezone(SHANGHAI).date().isoformat():
            continue
        close=session_close_at(symbol,context["session_date"])
        if not close < now <= close+timedelta(hours=2):
            continue
        from datetime import date
        day=date.fromisoformat(context["session_date"])
        bars=get_intraday_bars("index",symbol,day)
        calendar=_calendar("HKEX" if symbol.startswith("HKEX:") else "CN")
        minutes=(close-calendar.session_open(day.isoformat()).to_pydatetime()).total_seconds()/60
        if calendar.session_has_break(day.isoformat()):
            minutes-=(calendar.session_break_end(day.isoformat())-calendar.session_break_start(day.isoformat())).total_seconds()/60
        latest=max((datetime.fromisoformat(b["time"]) for b in bars),default=None)
        if len(bars)<minutes*0.95 or latest is None or latest<close-timedelta(minutes=2):
            result.append(symbol)
    return result


async def sync_primary_index_minutes():
    """Bounded rotation covers all supported primary indices without browser subscriptions."""
    now=shanghai_now()
    due=[s for s in due_primary_indices(now) if s not in _index_attempt_at or now-_index_attempt_at[s]>=timedelta(minutes=3)]
    selected=rotate_symbols(due,limit=4)
    for symbol in selected:
        _index_attempt_at[symbol]=now
    # Only selected indices are eligible, including missing post-close sessions.
    return await sync_intraday_data(symbols=selected,trading_only=False,scope="index")


_stock_attempts: dict[str, datetime] = {}


async def sync_watched_stocks() -> dict[str, int]:
    """盘中追踪订阅，休市只补采尚未覆盖早盘和收盘的证券。"""
    from app.modules.quotes.intraday_repository import get_intraday_bars
    from app.modules.quotes.trading_calendar import session_close_at

    now = shanghai_now()
    due = []
    active = watched_symbols("stock")
    for symbol in set(_stock_attempts).difference(active):
        del _stock_attempts[symbol]
    for symbol in active:
        if delayed_stock_window(symbol, now):
            # 高频检查新订阅，同一股票仍按分钟限频。
            if symbol not in _stock_attempts or now - _stock_attempts[symbol] >= timedelta(minutes=1):
                due.append(symbol)
            continue
        if symbol in _stock_attempts and now - _stock_attempts[symbol] < timedelta(minutes=10):
            continue
        day = session_context(symbol, now)["session_date"]
        close = session_close_at(symbol, day)
        published = now - timedelta(minutes=STOCK_QUOTE_DELAY_MINUTES)
        if published < close.replace(hour=9, minute=31):
            continue
        rows = get_intraday_bars("stock", symbol, close.date())
        if rows:
            first, last = [datetime.fromisoformat(row["time"]).astimezone(SHANGHAI) for row in (rows[0], rows[-1])]
            noon = close.replace(hour=12, minute=0) if symbol.startswith("HKEX:") else close.replace(hour=11, minute=30)
            expected = close if published >= close else min(noon, published)
            if first <= close.replace(hour=9, minute=31) and last >= expected:
                continue
        due.append(symbol)
    selected = rotate_symbols(due, limit=2)
    for symbol in selected:
        _stock_attempts[symbol] = now
    return await sync_intraday_data(symbols=selected, scope="stock")


async def sync_intraday_data(symbols: list[str] | None = None, *, trading_only: bool = False, scope: str = "all") -> dict[str, int]:
    """跟踪已有市场指数与股票，最多同时调用两个来源。"""
    if scope not in {"all", "stock", "index"}:
        raise ValueError("invalid market scope")
    active = watched_symbols(None if scope == "all" else scope)
    # 分时采集只跟随正在打开的图表；未订阅的指数报价和股票报价由批量任务独立刷新。
    selected = list(dict.fromkeys(symbols)) if symbols is not None else rotate_symbols(active)
    semaphore = asyncio.Semaphore(2)

    async def collect(symbol: str) -> int:
        kind = "index" if symbol in INDEX_CODE_BY_SYMBOL or symbol in HK_TIMELINE_INDICES else "stock"
        if scope != "all" and kind != scope:
            return 0
        if symbol.startswith("HKEX:") and not symbol.split(":", 1)[1].isdigit() and symbol not in HK_TIMELINE_INDICES:
            # 未接入的香港指数不误送到港股个股分钟接口。
            return 0
        if kind == "stock" and not _market_code(symbol):
            return 0
        if trading_only and not (delayed_stock_window(symbol) if kind == "stock" else trading_window(symbol)):
            return 0
        async with semaphore:
            started = datetime.now(ZoneInfo("UTC"))
            try:
                # Sina 分钟源偶尔需要十多秒返回，给足等待时间但仍限制单源占用时长。
                async with asyncio.timeout(45):
                    provider, source_api, bars = await fetch_intraday(kind, symbol, target_date=session_context(symbol, shanghai_now())["session_date"])
                # 股票分钟线只有满固定延迟窗口后才入库，丢弃当前仍在形成的行情。
                now = shanghai_now()
                target_date = now.date().isoformat() if trading_only else session_context(symbol, now)["session_date"]
                publish_before = now - timedelta(minutes=STOCK_QUOTE_DELAY_MINUTES) if kind == "stock" else now
                bars = [bar for bar in bars if datetime.fromisoformat(bar["time"]).astimezone(SHANGHAI).date().isoformat() == target_date
                        and datetime.fromisoformat(bar["time"]).astimezone(SHANGHAI) <= publish_before]
                count = save_intraday_bars(kind, symbol, bars, provider, source_api)
                age = None
                if kind == "index" and count and trading_window(symbol, now):
                    latest = max(datetime.fromisoformat(bar["time"]) for bar in bars)
                    age = observed_quote_age(symbol, latest, now)
                # 将真实采集时的延时写入同步日志，后续覆盖分钟 K 线不会抹掉观测。
                observation = f"quote_age_seconds={age}" if age is not None else None
                _write_sync_log(f"minute:{symbol}", "success" if count else "empty", started, count, observation)
                LOGGER.info("一分钟行情已保存：%s %s 行", symbol, count)
                return count
            except Exception as error:
                failure = str(error) if str(error).startswith("AKShare 请求失败：") else type(error).__name__
                _write_sync_log(f"minute:{symbol}", "failed", started, 0, failure)
                LOGGER.warning("一分钟行情采集失败：%s %s", symbol, failure)
                return 0

    # 每轮必须在下一个分钟触发前结束，超时子进程由来源客户端同步回收。
    tasks = [asyncio.create_task(collect(symbol)) for symbol in selected]
    if not tasks:
        return {"symbols": 0, "succeeded": 0, "rows": 0}
    done, pending = await asyncio.wait(tasks, timeout=50)
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    counts = [task.result() for task in done if not task.cancelled() and task.exception() is None]
    return {"symbols": len(selected), "succeeded": sum(count > 0 for count in counts), "rows": sum(counts)}
