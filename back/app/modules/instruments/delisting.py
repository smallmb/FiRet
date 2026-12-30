"""退市股票识别与状态同步：写入 is_delisted / delisted_at 并停用后续一切采集。"""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Any, Sequence

from sqlalchemy import delete, select, text, update

from app.adapters.akshare.delisted import DelistedRecord, fetch_a_share_delisted
from app.modules.instruments.exchange_models import AStockDimension
from app.modules.instruments.instrument_model import InstrumentDimension
from app.platform.sync_log_model import SyncLog
from app.platform.collector_lock import collector_lock
from app.platform.database import get_engine, get_session_factory

LOGGER = logging.getLogger(__name__)
DELIST_LOCK_ID = 76002891

_DDL_STATEMENTS = (
    "ALTER TABLE dim_a_stock ADD COLUMN IF NOT EXISTS is_delisted BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE dim_a_stock ADD COLUMN IF NOT EXISTS delisted_at DATE",
    "ALTER TABLE dim_hk_stock ADD COLUMN IF NOT EXISTS is_delisted BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE dim_hk_stock ADD COLUMN IF NOT EXISTS delisted_at DATE",
    "ALTER TABLE dim_instrument ADD COLUMN IF NOT EXISTS is_delisted BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE dim_instrument ADD COLUMN IF NOT EXISTS delisted_at DATE",
)


def ensure_delisting_columns() -> None:
    """幂等补充退市标记字段，兼容已有数据库且不触动历史数据。"""
    with get_engine().begin() as connection:
        for ddl in _DDL_STATEMENTS:
            connection.execute(text(ddl))


def _clear_fuyao_queue(session: Any, symbols: list[str]) -> int:
    """从 Fuyao 待采集队列中移除已退市股票，避免继续抓取新闻、估值或财报。"""
    if not symbols:
        return 0
    exists = session.execute(text("SELECT to_regclass('public.fuyao_task')")).scalar_one_or_none()
    if not exists:
        return 0
    result = session.execute(
        text("DELETE FROM fuyao_task WHERE symbol = ANY(:symbols)"),
        {"symbols": symbols},
    )
    return int(result.rowcount or 0)


def sync_delisted_stocks(
    records: Sequence[DelistedRecord] | None = None,
    *,
    use_lock: bool = True,
) -> dict[str, Any]:
    """核对交易所退市名单并将命中股票标记为已退市（is_delisted=True, is_active=False）。"""
    ensure_delisting_columns()
    started = datetime.now(timezone.utc)

    def _run() -> dict[str, Any]:
        errors: list[str] = []
        if records is None:
            fetched, errors = fetch_a_share_delisted()
        else:
            fetched = list(records)

        by_symbol = {rec.symbol: rec for rec in fetched}
        matched_symbols: list[str] = []
        newly_marked: list[str] = []
        updated_instruments = 0
        cleared_tasks = 0

        if by_symbol:
            with get_session_factory()() as session, session.begin():
                existing_rows = session.execute(
                    select(
                        AStockDimension.symbol,
                        AStockDimension.is_delisted,
                        AStockDimension.is_active,
                        AStockDimension.delisted_at,
                    ).where(AStockDimension.symbol.in_(list(by_symbol)))
                ).all()

                for symbol, already_delisted, is_active, existing_date in existing_rows:
                    matched_symbols.append(symbol)
                    rec = by_symbol[symbol]
                    next_date = rec.delisted_at or existing_date
                    if not already_delisted or is_active or (next_date != existing_date):
                        session.execute(
                            update(AStockDimension)
                            .where(AStockDimension.symbol == symbol)
                            .values(
                                is_delisted=True,
                                is_active=False,
                                delisted_at=next_date,
                            )
                        )
                        if not already_delisted:
                            newly_marked.append(symbol)

                    inst_result = session.execute(
                        update(InstrumentDimension)
                        .where(
                            InstrumentDimension.symbol == symbol,
                            InstrumentDimension.instrument_type == "stock",
                            (
                                InstrumentDimension.is_delisted.is_(False)
                                | InstrumentDimension.is_active.is_(True)
                                | InstrumentDimension.delisted_at.is_(None)
                            ),
                        )
                        .values(
                            is_delisted=True,
                            is_active=False,
                            delisted_at=next_date,
                        )
                    )
                    updated_instruments += int(inst_result.rowcount or 0)

                if matched_symbols:
                    cleared_tasks = _clear_fuyao_queue(session, matched_symbols)

        completed = datetime.now(timezone.utc)
        status = "failed" if (errors and not fetched) else "partial" if errors else "success"
        summary_parts = [
            f"fetched={len(fetched)}",
            f"matched={len(matched_symbols)}",
            f"newly_marked={len(newly_marked)}",
            f"cleared_tasks={cleared_tasks}",
        ]
        if newly_marked:
            summary_parts.append("symbols=" + ",".join(sorted(newly_marked)[:12]))
        if errors:
            summary_parts.append("errors=" + ",".join(errors))

        with get_session_factory()() as session, session.begin():
            session.add(
                SyncLog(
                    category="delisted_stocks:CN",
                    status=status,
                    started_at=started,
                    completed_at=completed,
                    row_count=len(newly_marked),
                    message="; ".join(summary_parts)[:500],
                )
            )

        LOGGER.info("退市股票核对完成: %s", "; ".join(summary_parts))
        return {
            "status": status,
            "fetched": len(fetched),
            "matched": len(matched_symbols),
            "newly_marked": sorted(newly_marked),
            "updated_instruments": updated_instruments,
            "cleared_tasks": cleared_tasks,
            "errors": errors,
        }

    if not use_lock:
        return _run()
    with collector_lock(DELIST_LOCK_ID) as acquired:
        if not acquired:
            return {"status": "locked", "fetched": 0, "matched": 0, "newly_marked": []}
        return _run()


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[3] / ".env")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print(sync_delisted_stocks())
