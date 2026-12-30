"""为市场总览和股票筛选器提供同一份已发布行情。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from app.modules.instruments.exchange_models import AStockDimension, HKStockDimension
from app.modules.quotes.delayed_snapshot_repository import market_rows
from app.modules.quotes.intraday_repository import shanghai_now
from app.modules.quotes.market_repository import get_quotes
from app.platform.database import get_session_factory


def published_market(market: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """读取完整启用目录，并按统一发布规则取得行情；无报价证券仍保留在目录中。"""
    dimension = HKStockDimension if market == "HKEX" else AStockDimension
    with get_session_factory()() as session:
        records = session.execute(
            select(dimension.symbol, dimension.code, dimension.name, dimension.market, dimension.currency)
            .where(dimension.is_active.is_(True))
        ).mappings().all()
    quotes = {row["symbol"]: row for row in get_quotes(market)}
    universe = [{**record, **quotes.get(record["symbol"], {})} for record in records]
    day, rows, metadata = market_rows(universe, market, shanghai_now())
    return universe, rows, {**metadata, "session_date": day.isoformat()}


def intraday_range(row: dict[str, Any]) -> float | None:
    """日内振幅以最低价为基准，与市场总览及筛选器保持一致。"""
    high, low = row.get("high"), row.get("low")
    if high is None or low is None or not 0 < float(low) <= float(high):
        return None
    return round((float(high) - float(low)) / float(low), 10)


def market_movers(rows: list[dict[str, Any]], limit: int) -> dict[str, list[dict[str, Any]]]:
    """在同一截面内排名，指标相同的证券按代码稳定排序。"""
    def ranked(candidates, key, descending=True):
        return sorted(
            candidates,
            key=lambda row: ((-1 if descending else 1) * key(row), row["symbol"]),
        )[:limit]

    enriched = [{**row, "volatility": intraday_range(row)} for row in rows]
    return {
        "gainers": ranked((r for r in enriched if r["change_percent"] > 0), lambda r: r["change_percent"]),
        "losers": ranked((r for r in enriched if r["change_percent"] < 0), lambda r: r["change_percent"], False),
        "active": ranked((r for r in enriched if r.get("turnover") is not None), lambda r: r["turnover"]),
        "volume": ranked((r for r in enriched if r.get("volume") is not None), lambda r: r["volume"]),
        "volatile": ranked((r for r in enriched if r["volatility"] is not None), lambda r: r["volatility"]),
    }
