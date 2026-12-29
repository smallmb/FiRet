"""PostgreSQL task queue with atomic claims, expiring leases and fenced completion.

Only short transactions are used; external requests must run outside them.
Business writes remain idempotent; the lease token fences queue state, not business writes.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from random import uniform
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert

from app.platform.task_model import collector_task as tasks

C = tasks.c
DUE = ("pending", "retry", "done", "empty")


def db_now(conn):
    return conn.scalar(sa.select(sa.func.clock_timestamp()))


def enqueue(conn, rows):
    """Insert only new keys; reseeding cannot erase imported progress or a lease."""
    total = 0
    # Bound bind parameter count, including legacy rows with many metadata fields.
    for offset in range(0, len(rows), 500):
        batch = rows[offset:offset + 500]
        result = conn.execute(insert(tasks).values(batch).on_conflict_do_nothing(
            index_elements=[C.symbol, C.kind]).returning(C.symbol))
        total += len(result.fetchall())
    return total


def claim(conn, *, max_attempts=4, lease_seconds=300, kinds=None):
    if max_attempts < 1 or lease_seconds < 30:
        raise ValueError("invalid queue policy")
    now = db_now(conn)
    scope = sa.true() if kinds is None else C.kind.in_(tuple(kinds))
    # Exhausted crashed tasks are quarantined rather than reclaimed indefinitely.
    conn.execute(sa.update(tasks).where(scope, C.status == "running", C.lease_until <= now,
        C.attempts >= max_attempts).values(status="dead", lease_token=None,
        lease_until=None, last_error="lease expired after final attempt",
        completed_at=now, updated_at=now))
    conn.execute(sa.update(tasks).where(scope, C.status.in_(("pending", "retry")),
        C.next_run_at <= now, C.attempts >= max_attempts).values(
        status="dead", last_error="retry budget exhausted", completed_at=now, updated_at=now))
    eligible = sa.or_(
        sa.and_(C.status.in_(DUE), C.next_run_at <= now),
        sa.and_(C.status == "running", C.lease_until <= now, C.attempts < max_attempts),
    )
    row = conn.execute(sa.select(tasks).where(scope, eligible).order_by(
        C.next_run_at, C.priority, C.symbol, C.kind).limit(1).with_for_update(skip_locked=True)).mappings().first()
    if row is None:
        return None
    attempts = 1 if row["status"] in ("done", "empty") else row["attempts"] + 1
    return dict(conn.execute(sa.update(tasks).where(C.symbol == row["symbol"], C.kind == row["kind"])
        .values(status="running", attempts=attempts, lease_token=uuid4(),
                lease_until=now + timedelta(seconds=lease_seconds), last_started_at=now, updated_at=now)
        .returning(*tasks.c)).mappings().one())


def owned(task, now):
    return sa.and_(C.symbol == task["symbol"], C.kind == task["kind"], C.status == "running",
                   C.lease_token == task["lease_token"], C.lease_until > now)


def renew(conn, task, *, lease_seconds=300):
    now = db_now(conn)
    return conn.execute(sa.update(tasks).where(owned(task, now)).values(
        lease_until=now + timedelta(seconds=lease_seconds), updated_at=now)).rowcount == 1


def classify(result):
    """Zero is a genuine empty outcome, not an exception or unexpected payload."""
    if isinstance(result, int) and not isinstance(result, bool) and result >= 0:
        return ("done" if result else "empty", result, None)
    if isinstance(result, dict) and "error" in result:
        message = str(result["error"])[:500]
        return ("deferred" if message.startswith("SourceCoolingDown:") else "retry"), 0, message
    return "retry", 0, "unexpected collector result type"


def retry_delay(attempts):
    # Cap the exponent before computing it and jitter retries to avoid synchronized bursts.
    return timedelta(seconds=min(14400, 300 * 2 ** min(max(0, attempts - 1), 6) * uniform(0.8, 1.2)))


def refresh_delay(kind, default_days=30):
    # Derived indicators and valuation change faster than static company attributes.
    return timedelta(days=min(default_days, {"technical": 1, "valuation_rows": 1,
        "financial_metrics": 7, "balance_metrics": 7, "financial_periods": 7,
        "dividends": 1}.get(kind, default_days)))


def finish(conn, task, result, *, max_attempts=4, refresh_days=30):
    now = db_now(conn)
    status, count, error = classify(result)
    deferred = status == "deferred"
    if status == "done":
        due = now + refresh_delay(task["kind"], refresh_days)
    elif status == "empty":
        due = now + timedelta(days=1 if task["kind"] == "technical" else 14)
    elif status == "deferred":
        status, due = "retry", now + timedelta(minutes=2)
    elif task["attempts"] >= max_attempts:
        status, due = "dead", now
    else:
        due = now + retry_delay(task["attempts"])
    values = dict(status=status, rows_written=C.rows_written + count, next_run_at=due,
                  lease_token=None, lease_until=None, completed_at=now, updated_at=now, last_error=error)
    if status == "done":
        values["last_success_at"] = now
    if deferred:
        # Open-circuit deferrals perform no upstream call and consume no retry budget.
        values["attempts"] = max(0, task["attempts"] - 1)
    updated = conn.execute(sa.update(tasks).where(owned(task, now)).values(**values))
    return status if updated.rowcount == 1 else None


def requeue_dead(conn, *, symbol=None, kind=None, kinds=None):
    now = db_now(conn)
    statement = sa.update(tasks).where(C.status == "dead")
    if kinds is not None:
        statement = statement.where(C.kind.in_(tuple(kinds)))
    if symbol is not None:
        statement = statement.where(C.symbol == symbol)
    if kind is not None:
        statement = statement.where(C.kind == kind)
    return conn.execute(statement.values(status="pending", attempts=0, next_run_at=now, updated_at=now)).rowcount


def summary(conn, *, kinds=None):
    now = db_now(conn)
    scope = sa.true() if kinds is None else C.kind.in_(tuple(kinds))
    rows = conn.execute(sa.select(C.status, sa.func.count()).where(scope).group_by(C.status)).all()
    due = conn.scalar(sa.select(sa.func.count()).select_from(tasks).where(scope, C.status.in_(DUE), C.next_run_at <= now))
    expired = conn.scalar(sa.select(sa.func.count()).select_from(tasks).where(scope, C.status == "running", C.lease_until <= now))
    last_success = conn.scalar(sa.select(sa.func.max(C.last_success_at)).where(scope))
    return {"at": now, "tasks": dict(rows), "ready_tasks": due, "expired_leases": expired, "last_success_at": last_success}
