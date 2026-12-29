"""Exclusive PostgreSQL leases for independent collector processes."""
from contextlib import contextmanager

from sqlalchemy import text

from app.platform.database import get_engine


@contextmanager
def collector_lock(key: int, *, shared: bool = False):
    """Hold a session advisory lock; never return a locked session to the pool."""
    connection = get_engine().connect()
    acquired = False
    acquire_sql = "SELECT pg_try_advisory_lock_shared(:key)" if shared else "SELECT pg_try_advisory_lock(:key)"
    release_sql = "SELECT pg_advisory_unlock_shared(:key)" if shared else "SELECT pg_advisory_unlock(:key)"
    try:
        acquired = bool(connection.scalar(text(acquire_sql), {"key": key}))
        connection.commit()
        yield acquired
    finally:
        try:
            if acquired:
                connection.rollback()
                released = connection.scalar(text(release_sql), {"key": key})
                connection.commit()
                if not released:
                    connection.invalidate()
        except Exception:
            connection.invalidate()
        finally:
            connection.close()
