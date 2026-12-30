"""在行情采集事务中维护统一证券维度。"""

from datetime import datetime
from typing import Any

from sqlalchemy import case
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.modules.instruments.instrument_model import InstrumentDimension


def upsert_instruments(
    session: Any,
    items: list[dict[str, Any]],
    instrument_type: str,
    provider: str,
    fetched_at: datetime,
) -> None:
    """将市场维度记录同步到统一证券维度，供财务和新闻表引用。"""
    unique_rows: dict[tuple[str, str], dict[str, Any]] = {}
    for item in items:
        symbol = item.get("symbol")
        market_code = item.get("market", "")
        if not symbol or not market_code:
            continue
        row = {
            "symbol": symbol,
            "instrument_type": instrument_type,
            "market": "HK" if market_code == "HKEX" else "CN",
            "name": item.get("name") or item.get("code") or symbol,
            "currency": item.get("currency") or ("HKD" if market_code == "HKEX" else "CNY"),
            "is_active": item.get("is_active", True),
            "source": item.get("source") or provider,
            "fetched_at": item.get("fetched_at") or fetched_at,
        }
        unique_rows[(instrument_type, symbol)] = row

    if not unique_rows:
        return

    statement = pg_insert(InstrumentDimension).values(list(unique_rows.values()))
    session.execute(statement.on_conflict_do_update(
        index_elements=[InstrumentDimension.instrument_type, InstrumentDimension.symbol],
        set_={
            "market": statement.excluded.market,
            "name": statement.excluded.name,
            "currency": statement.excluded.currency,
            "is_active": case(
                (InstrumentDimension.is_delisted.is_(True), False),
                else_=statement.excluded.is_active,
            ),
            "source": statement.excluded.source,
            "fetched_at": statement.excluded.fetched_at,
        },
    ))
