"""封装 A 股、港股和指数的来源选择及统一字段转换。"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from app.adapters.akshare.client import request
from app.adapters.akshare.normalize import _bar_records
from app.adapters.akshare.normalize import _index_records
from app.adapters.akshare.normalize import _quote_records


async def fetch_quotes(market: str) -> tuple[str, str, list[dict[str, Any]]]:
    """分别获取 A 股或港股现货报价。"""
    task = "quotes_hk" if market == "HKEX" else "quotes_cn"
    # 新浪港股现货按每页 60 只顺序返回，整组请求需要容纳完整翻页。
    result = await request(task, timeout_seconds=240 if market == "HKEX" else 90)
    rows = _quote_records(result["records"], market)
    if market != "HKEX" and result["provider"] in {"Tencent", "Eastmoney"}:
        for row in rows:
            # 腾讯和东方财富的 A 股现货成交量均以手计，统一转换为股。
            row["volume"] *= 100
    for row in rows:
        row["volume_unit"] = "share"
    if not rows:
        raise RuntimeError("行情源没有可用证券报价。")
    return result["provider"], task, rows


async def fetch_indices(market: str) -> tuple[str, str, list[dict[str, Any]]]:
    """分别获取大陆指数或香港指数现货。"""
    task = "indices_hk" if market == "HKEX" else "indices_cn"
    provider = "Sina" if market == "HKEX" else "Eastmoney"
    result = await request(task, {"provider": provider}, timeout_seconds=21)
    rows = [row for row in _index_records(result["records"], market)
            if row["price"] > 0 and row["volume"] >= 0 and row["turnover"] >= 0]
    if result["provider"] != provider or not rows:
        raise RuntimeError(f"{provider} 无有效指数报价")
    return provider, task, rows


async def fetch_stock_bars(
    market: str,
    code: str,
    adjust: str,
    start_date: date,
    end_date: date,
) -> tuple[str, str, list[dict[str, Any]]]:
    """获取 A 股或港股日 K 并标准化成交量及 OHLC 字段。"""
    result = await request("stock_bars", {
        "market": market,
        "code": code,
        "adjust": adjust,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
    })
    rows = [row for row in _bar_records(result["records"])
            if start_date.isoformat() <= str(row["time"])[:10] <= end_date.isoformat()]
    normalize_stock_bar_volume(rows, market, code, result["provider"])
    if not rows:
        raise RuntimeError("历史行情源没有可用日 K。")
    return result["provider"], "stock_bars", rows


def normalize_stock_bar_volume(rows: list[dict[str, Any]], market: str, code: str, provider: str) -> None:
    """统一日线成交量为股，普通采集和全量回填共用相同的单位规则。"""
    if market == "HKEX":
        return
    # 东财日线以手返回；本机腾讯适配器将深市 000 股票误归为指数，漏转了手为股。
    if provider == "Eastmoney" or (provider == "Tencent" and market == "SZSE" and code.startswith("000")):
        for row in rows:
            row["volume"] *= 100


async def fetch_index_bars(
    code: str,
    start_date: date,
    end_date: date,
    market: str = "CN",
) -> tuple[str, str, list[dict[str, Any]]]:
    """获取大陆或香港指数历史日 K。"""
    task = "index_bars_hk" if market == "HKEX" else "index_bars_cn"
    result = await request(task, {
        "code": code,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
    })
    rows = _bar_records(result["records"])
    if task == "index_bars_cn" and result["provider"] == "Tencent":
        for row in rows:
            row["volume"] = row["turnover"] * 100
            row["turnover"] = 0.0
    rows = [
        row for row in rows
        if start_date <= date.fromisoformat(str(row["time"])[:10]) <= end_date
    ]
    if not rows:
        raise RuntimeError("指数历史行情源没有可用日 K。")
    return result["provider"], task, rows


def default_stock_symbols() -> list[str]:
    """从现有市场页快照选择已展示的 A 股作为首批历史 K 线对象。"""
    from pathlib import Path
    import json

    snapshot_path = Path(__file__).resolve().parents[4] / "stock-analysis-web" / "public" / "static" / "data" / "stock-market-snapshot.json"
    try:
        snapshot = json.loads(snapshot_path.read_text(encoding="utf-8-sig"))
        symbols = [str(value).upper() for value in (snapshot.get("quotes") or {})]
        return symbols
    except (OSError, json.JSONDecodeError):
        return []


def lookback_start(years: int = 5) -> date:
    """为日 K 首次回填提供最近若干年的起始日期。"""
    return date.today() - timedelta(days=365 * years)
