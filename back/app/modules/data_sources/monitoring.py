"""Bounded, read-only operational metrics; no upstream requests."""
from datetime import timedelta

import sqlalchemy as sa
from app.platform import task_queue
from app.modules.data_sources.roles import ROLE_KINDS
from app.platform.sync_log_model import SyncLog


def collector_health(conn, *, hours=24):
    if not 1 <= hours <= 168:
        raise ValueError("invalid observation window")
    now = task_queue.db_now(conn)
    family = sa.func.split_part(SyncLog.category, ":", 1)
    rows = conn.execute(sa.select(
        family.label("family"), SyncLog.status, sa.func.count().label("runs"),
        sa.func.coalesce(sa.func.sum(SyncLog.row_count), 0).label("reported_rows"),
        sa.func.max(SyncLog.completed_at).label("last_completed_at"),
    ).where(SyncLog.completed_at >= now - timedelta(hours=hours))
      .group_by(family, SyncLog.status).order_by(family, SyncLog.status)).mappings().all()
    available = conn.scalar(sa.select(sa.func.to_regclass("collector_task"))) is not None
    return {"observed_at": now, "window_hours": hours,
            "runs": [dict(row) for row in rows],
            "fundamentals_queue": {"configured": available, **(task_queue.summary(conn, kinds=ROLE_KINDS["company"]) if available else {})},
            "technical_queue": {"configured": available, **(task_queue.summary(conn, kinds=ROLE_KINDS["technical"]) if available else {})},
            "note": "Historical run metrics; not a process liveness probe."}
