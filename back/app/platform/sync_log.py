"""Generic persisted run log."""
from datetime import datetime
from app.platform.database import get_session_factory
from app.platform.sync_log_model import SyncLog

def log_sync(
    category: str,
    status: str,
    started_at: datetime,
    completed_at: datetime,
    row_count: int,
    message: str | None = None,
) -> None:
    """写入行情同步任务运行记录。"""
    with get_session_factory()() as session, session.begin():
        session.add(SyncLog(
            category=category,
            status=status,
            started_at=started_at,
            completed_at=completed_at,
            row_count=row_count,
            message=message,
        ))
