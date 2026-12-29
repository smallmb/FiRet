"""将 AKShare 行情独立采集并写入 PostgreSQL。"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import date, datetime, timedelta, timezone
from typing import Any, Awaitable, Callable

from app.adapters.akshare.market import (
    default_stock_symbols,
    fetch_index_bars,
    fetch_indices,
    fetch_quotes,
    fetch_stock_bars,
    lookback_start,
)
from app.adapters.akshare.index_catalog import HK_INDEX_CATALOG, MAINLAND_INDEX_CATALOG
from app.platform.sync_log import log_sync
from app.modules.quotes.market_repository import latest_index_bar_date, latest_stock_bar_date, save_index_bars, save_index_dimensions, save_indices, save_quotes, save_stock_bars
from app.modules.instruments.codes import INDEX_CODE_BY_SYMBOL
from app.modules.instruments.codes import RETIRED_INDICES
from app.modules.quotes.trading_calendar import completed_daily_date

LOGGER = logging.getLogger("market_sync")
DEFAULT_HONG_KONG_INDEX_SYMBOLS = (
    "HKEX:HSI", "HKEX:HSTECH", "HKEX:HSCEI", "HKEX:HSC50", "HKEX:HSCI",
    "HKEX:HSMI", "HKEX:HSSI", "HKEX:HSCIFN", "HKEX:HSCIEN", "HKEX:HSC", "HKEX:HSCICH",
)


def _tracked_symbols(overrides: list[str] | None = None) -> list[str]:
    """组合前端已有 A 股样本和用户指定的港股代码。"""
    configured = [value.strip().upper() for value in os.getenv("MARKET_SYNC_SYMBOLS", "HKEX:00700").split(",") if value.strip()]
    selected = overrides if overrides is not None else [*default_stock_symbols(), *configured]
    return list(dict.fromkeys(str(value).strip().upper() for value in selected if value and str(value).strip()))


def _write_sync_log(category: str, status: str, started: datetime, count: int, message: str | None) -> None:
    """安全记录任务状态；日志写入失败时保留任务本身的结果。"""
    try:
        log_sync(category, status, started, datetime.now(timezone.utc), count, message)
    except Exception:
        LOGGER.warning("无法将同步状态写入 PostgreSQL：%s", category)


async def _run_collection(
    category: str,
    fetcher: Callable[[], Awaitable[tuple[str, str, list[dict[str, Any]]]]],
    saver: Callable[[list[dict[str, Any]], str, str], int],
) -> list[dict[str, Any]]:
    """执行单项来源采集、数据库写入和同步状态记录。"""
    started = datetime.now(timezone.utc)
    try:
        provider, source_api, items = await fetcher()
        if not items:
            _write_sync_log(category, "empty", started, 0, "source returned no records")
            return []
        source = f"AKShare · {provider}"
        count = saver(items, source, source_api)
        _write_sync_log(category, "empty" if not count else ("partial" if count < len(items) else "success"), started, count, None)
        return items
    except Exception as error:
        _write_sync_log(category, "failed", started, 0, type(error).__name__)
        LOGGER.warning("行情采集失败：%s", category)
        return []


async def _sync_quotes_and_indices(*, include_stock_quotes: bool = False, scope: str = "all") -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """独立采集 A 股、港股及两地指数现货报价。"""
    try:
        if scope != "stock":
            save_index_dimensions(
                [*MAINLAND_INDEX_CATALOG, *HK_INDEX_CATALOG],
                "FiReT index catalog", "configured-index-catalog",
            )
    except Exception:
        LOGGER.warning("Index catalog update failed")
    if include_stock_quotes and scope != "index":
        quotes_cn = await _run_collection("quotes_cn", lambda: fetch_quotes("CN"), save_quotes)
        quotes_hk = await _run_collection("quotes_hk", lambda: fetch_quotes("HKEX"), save_quotes)
    else:
        quotes_cn, quotes_hk = [], []
    if scope == "stock":
        return quotes_cn + quotes_hk, []
    indices_cn = await _run_collection("indices_cn", lambda: fetch_indices("CN"), save_indices)
    indices_hk = await _run_collection("indices_hk", lambda: fetch_indices("HKEX"), save_indices)
    return quotes_cn + quotes_hk, indices_cn + indices_hk


async def _sync_stock_history(symbol: str, adjust_mode: str, years: int, *, recovery_start=None) -> int:
    """更新单只已跟踪股票的最近五年日 K。"""
    from app.modules.instruments.codes import _market_code
    from app.modules.instruments.codes import _stock_currency

    parsed = _market_code(symbol)
    if not parsed and symbol.startswith("HKEX:"):
        parsed = _market_code(symbol, "HK")
    if not parsed:
        LOGGER.warning("跳过不支持的股票代码：%s", symbol)
        return 0
    exchange, code, canonical = parsed
    worker_adjust = "" if adjust_mode == "none" else adjust_mode
    currency = _stock_currency(exchange, code)
    started = datetime.now(timezone.utc)
    try:
        if recovery_start is None:
            last_date = latest_stock_bar_date(canonical, adjust_mode)
            start_date = max(lookback_start(years), last_date - timedelta(days=5)) if last_date else lookback_start(years)
        else:
            start_date = recovery_start
        end_date = completed_daily_date(canonical, started)
        if start_date > end_date:
            return 0
        provider, source_api, bars = await fetch_stock_bars(
            exchange,
            code,
            worker_adjust,
            start_date,
            end_date,
        )
        bars = [bar for bar in bars if start_date.isoformat() <= str(bar.get("time", ""))[:10] <= end_date.isoformat()]
        count = save_stock_bars(
            canonical,
            bars,
            adjust_mode=adjust_mode,
            missing_only=recovery_start is not None,
            currency=currency,
            provider=f"AKShare · {provider}",
            source_api=source_api,
        )
        latest = max((str(bar["time"])[:10] for bar in bars), default="")
        status = "empty" if not count else ("success" if latest == end_date.isoformat() else "partial")
        _write_sync_log(f"bars:{canonical}:{adjust_mode}", status, started, count,
                        f"{provider} latest={latest} target={end_date}")
        return count
    except Exception as error:
        _write_sync_log(f"bars:{canonical}:{adjust_mode}", "failed", started, 0, type(error).__name__)
        LOGGER.warning("个股日 K 采集失败：%s", canonical)
        return 0


async def _sync_index_history(symbol: str, years: int, *, recovery_start=None) -> int:
    """更新一个大陆或香港指数的日 K。"""
    code = INDEX_CODE_BY_SYMBOL.get(symbol)
    market = "CN"
    if not code and symbol.startswith("HKEX:"):
        code = symbol.split(":", 1)[1]
        market = "HKEX"
    if not code:
        return 0
    started = datetime.now(timezone.utc)
    try:
        if recovery_start is None:
            last_date = latest_index_bar_date(symbol)
            start_date = max(lookback_start(years), last_date - timedelta(days=5)) if last_date else lookback_start(years)
        else:
            start_date = recovery_start
        end_date = completed_daily_date(symbol, started)
        if start_date > end_date:
            return 0
        provider, source_api, bars = await fetch_index_bars(code, start_date, end_date, market)
        bars = [bar for bar in bars if start_date.isoformat() <= str(bar.get("time", ""))[:10] <= end_date.isoformat()]
        count = save_index_bars(
            symbol,
            bars,
            missing_only=recovery_start is not None,
            currency="HKD" if market == "HKEX" else "CNY",
            provider=f"AKShare · {provider}",
            source_api=source_api,
        )
        latest = max((str(bar["time"])[:10] for bar in bars), default="")
        status = "empty" if not count else ("success" if latest == end_date.isoformat() else "partial")
        _write_sync_log(f"index_bars:{symbol}", status, started, count,
                        f"{provider} latest={latest} target={end_date}")
        return count
    except Exception as error:
        _write_sync_log(f"index_bars:{symbol}", "failed", started, 0, type(error).__name__)
        LOGGER.warning("指数日 K 采集失败：%s", symbol)
        return 0


async def sync_market_data(
    symbols: list[str] | None = None,
    *,
    adjust_mode: str | None = None,
    years: int = 5,
    include_history: bool = True,
    include_stock_quotes: bool = False,
    scope: str = "all",
) -> dict[str, int]:
    """按固定延迟策略同步指数、股票历史，并按需采集股票现货快照。"""
    if scope not in {"all", "stock", "index"}:
        raise ValueError("invalid market scope")
    selected_adjust = (adjust_mode or os.getenv("STOCK_DEFAULT_ADJUST", "none")).lower()
    if selected_adjust not in {"none", "qfq", "hfq"}:
        raise ValueError("复权方式仅支持 none、qfq 和 hfq。")
    quotes, indices = await _sync_quotes_and_indices(include_stock_quotes=include_stock_quotes, scope=scope)
    result = {"quotes": len(quotes), "indices": len(indices), "stock_bars": 0, "index_bars": 0}
    if not include_history:
        return result
    selected_symbols = [] if scope == "index" else _tracked_symbols(symbols)
    semaphore = asyncio.Semaphore(2)

    async def limited_stock(symbol: str) -> int:
        async with semaphore:
            return await _sync_stock_history(symbol, selected_adjust, years)

    stock_counts = await asyncio.gather(*(limited_stock(symbol) for symbol in selected_symbols))
    result["stock_bars"] = sum(stock_counts)
    if scope == "stock":
        return result

    # 默认回填市场页展示的大陆主要指数和截图中的香港指数系列。
    index_names = list(INDEX_CODE_BY_SYMBOL)
    configured_indices = [
        value.strip().upper()
        for value in os.getenv("MARKET_SYNC_INDEX_SYMBOLS", "").split(",")
        if value.strip() and value.strip().upper() not in RETIRED_INDICES
    ]
    if configured_indices:
        index_names.extend(configured_indices)
    else:
        available_hk = {item.get("symbol") for item in indices if item.get("market") == "HKEX"}
        index_names.extend(symbol for symbol in DEFAULT_HONG_KONG_INDEX_SYMBOLS if symbol in available_hk)
    index_names = list(dict.fromkeys(index_names))

    async def limited_index(symbol: str) -> int:
        async with semaphore:
            return await _sync_index_history(symbol, years)

    index_counts = await asyncio.gather(*(limited_index(symbol) for symbol in index_names))
    result["index_bars"] = sum(index_counts)
    return result
