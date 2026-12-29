"""Opt-in PostgreSQL fundamentals queue. Import the existing SQLite state before cutover.

Usage: python -m scripts.run_fundamentals_queue --status
       python -m scripts.run_fundamentals_queue --import-legacy
       python -m scripts.run_fundamentals_queue --seed
       python -m scripts.run_fundamentals_queue --continuous
"""
from __future__ import annotations

import argparse
import json
import logging
import sqlite3
import time
from contextlib import closing, contextmanager, ExitStack
from datetime import datetime, timedelta, timezone
from threading import Event, Thread

from app.platform import task_queue as queue
from app.modules.data_sources.roles import ROLE_KINDS, ROLE_LOCKS, FUNDAMENTALS_PARENT_LOCK
from app.platform.collector_lock import collector_lock
from app.modules.fundamentals import legacy_worker as legacy
from app.platform.database import get_engine

LOGGER = logging.getLogger(__name__)
UTC = timezone.utc


@contextmanager
def transaction(engine):
    with engine.begin() as conn:
        conn.exec_driver_sql("SET LOCAL statement_timeout = '30s'")
        conn.exec_driver_sql("SET LOCAL lock_timeout = '5s'")
        yield conn


def parse_time(value):
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def legacy_row(row, now, refresh_days=30):
    """Preserve completed work and retry deadlines, never overwrite an existing task."""
    status = row["status"]
    completed = parse_time(row["completed_at"])
    attempts = int(row["attempts"])
    if status == "done":
        due = (completed or now) + queue.refresh_delay(row["kind"], refresh_days)
    elif status == "blocked":
        # Legacy blocked rows already have a weekly cooldown; allow a fresh retry cycle.
        status, attempts = "retry", 0
        due = parse_time(row["next_try_at"]) or now
    elif status in ("empty", "retry", "pending"):
        due = parse_time(row["next_try_at"]) or now
    else:
        raise ValueError(f"unsupported legacy task state: {status}")
    return dict(symbol=row["symbol"], kind=row["kind"], market=row["market"],
                priority=row["priority"], status=status, attempts=attempts,
                rows_written=row["rows_written"], next_run_at=due,
                last_started_at=parse_time(row["last_started_at"]), completed_at=completed,
                last_success_at=completed if status == "done" else None,
                last_error=row["last_error"], updated_at=now)


def import_legacy(conn, path, refresh_days):
    if not path.is_file():
        raise FileNotFoundError(path)
    total = 0
    now = queue.db_now(conn)
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True, timeout=5)) as source:
        source.row_factory = sqlite3.Row
        cursor = source.execute("SELECT * FROM crawl_task ORDER BY symbol,kind")
        while batch := cursor.fetchmany(500):
            total += queue.enqueue(conn, [legacy_row(row, now, refresh_days) for row in batch])
    return total


def seed(engine, refresh_days, *, role=None):
    plan, universe, eligible = legacy.build_task_plan()
    with transaction(engine) as conn:
        now = queue.db_now(conn)
        rows = [dict(symbol=symbol, kind=kind, market=market, priority=priority,
                     status=status, next_run_at=now if status == "pending" else
                     now + queue.refresh_delay(kind, refresh_days))
                for symbol, kind, market, priority, status in plan
                if role is None or kind in ROLE_KINDS[role]]
        inserted = queue.enqueue(conn, rows)
    return {"universe": universe, "eligible": eligible, "inserted": inserted}


@contextmanager
def heartbeat(engine, task, lease_seconds):
    """Renew the lease while source I/O runs outside the database transaction."""
    stop, lost = Event(), Event()

    def maintain():
        while not stop.wait(lease_seconds / 3):
            try:
                with transaction(engine) as conn:
                    if not queue.renew(conn, task, lease_seconds=lease_seconds):
                        lost.set()
                        return
            except Exception:
                LOGGER.exception("Lease renewal failed")
                lost.set()
                return

    thread = Thread(target=maintain, name="fundamentals-lease-heartbeat", daemon=True)
    thread.start()
    try:
        yield lost
    finally:
        stop.set()
        thread.join()


def stop_path(role):
    return legacy.VAR / f"collector_{role}.stop"


def pause(seconds, marker):
    deadline = time.monotonic() + seconds
    while not marker.exists() and time.monotonic() < deadline:
        time.sleep(min(0.5, max(0, deadline - time.monotonic())))


def run_worker(engine, args):
    marker = stop_path(args.role)
    marker.unlink(missing_ok=True)
    if args.role == "company":
        legacy.STOP.unlink(missing_ok=True)
    processed = 0
    last_seed = time.monotonic()
    print(json.dumps(seed(engine, args.refresh_days, role=args.role), ensure_ascii=False), flush=True)
    while not marker.exists() and not (args.role == "company" and legacy.STOP.exists()):
        if args.limit and processed >= args.limit:
            break
        if time.monotonic() - last_seed >= args.rescan_seconds:
            print(json.dumps(seed(engine, args.refresh_days, role=args.role), ensure_ascii=False), flush=True)
            last_seed = time.monotonic()
        with transaction(engine) as conn:
            task = queue.claim(conn, max_attempts=args.max_attempts, lease_seconds=args.lease_seconds, kinds=ROLE_KINDS[args.role])
        if task is None:
            if not args.continuous:
                break
            pause(30, marker)
            continue
        with heartbeat(engine, task, args.lease_seconds) as lost:
            try:
                if args.role == "technical":
                    from app.modules.technical.compute import calculate_stock
                    result = calculate_stock(task["symbol"])
                else:
                    result = legacy.action(task["symbol"], task["kind"])
            except Exception as exc:
                result = {"error": f"{type(exc).__name__}: {str(exc)[:300]}"}
        if lost.is_set():
            raise RuntimeError("Task lease lost; stop worker to avoid further overlapping work")
        with transaction(engine) as conn:
            status = queue.finish(conn, task, result, max_attempts=args.max_attempts,
                                  refresh_days=args.refresh_days)
        if status is None:
            raise RuntimeError("Task lease expired before completion")
        processed += 1
        print(json.dumps({"symbol": task["symbol"], "kind": task["kind"], "status": status,
                          "attempt": task["attempts"]}, ensure_ascii=False), flush=True)
        if not args.continuous:
            break
        from app.modules.quotes.trading_calendar import collection_window
        now = datetime.now(timezone.utc)
        busy = any(collection_window(symbol,now) for symbol in ("SSE:600519","HKEX:00700"))
        # 外部接口由适配器按接口限速，市场开市时队列任务只保留短暂停顿。
        interval = max(args.min_interval, 3) if busy else args.min_interval
        pause(interval, marker)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    for flag in ("status", "import-legacy", "seed", "once", "continuous", "requeue-dead", "stop"):
        group.add_argument("--"+flag, action="store_true")
    p.add_argument("--role", choices=tuple(ROLE_KINDS), default="company")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--lease-seconds", type=int, default=300)
    p.add_argument("--min-interval", type=float, default=3)
    p.add_argument("--max-attempts", type=int, default=4)
    p.add_argument("--refresh-days", type=int, default=30)
    p.add_argument("--rescan-seconds", type=int, default=21600)
    p.add_argument("--symbol")
    p.add_argument("--kind")
    args = p.parse_args()
    if not (0 <= args.limit and 1 <= args.max_attempts <= 20 and args.lease_seconds >= 60
            and args.min_interval >= 1 and args.refresh_days >= 1 and args.rescan_seconds >= 60):
        p.error("invalid worker policy")
    if args.requeue_dead and not (args.symbol or args.kind):
        p.error("requeue requires --symbol or --kind to avoid retry storms")
    if args.stop:
        legacy.VAR.mkdir(parents=True, exist_ok=True)
        stop_path(args.role).touch()
        return 0
    if args.kind and args.kind not in ROLE_KINDS[args.role]:
        p.error("task kind does not belong to selected role")
    logging.basicConfig(level=logging.INFO)
    engine = get_engine()
    if args.status:
        with engine.connect() as conn:
            result = queue.summary(conn, kinds=ROLE_KINDS[args.role])
        print(json.dumps(result, default=str, ensure_ascii=False, indent=2))
        return 0
    legacy.VAR.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        # Import must be exclusive to both new workers. Legacy entry point also
        # holds this parent lock exclusively. Company retains the old file lock.
        exclusive = args.import_legacy
        if not stack.enter_context(collector_lock(FUNDAMENTALS_PARENT_LOCK, shared=not exclusive)):
            LOGGER.error("Conflicting legacy/import collector is active")
            return 1
        if exclusive or args.role == "company":
            stack.enter_context(closing(legacy.acquire_lock()))
        if not exclusive and not stack.enter_context(collector_lock(ROLE_LOCKS[args.role])):
            LOGGER.error("Collector role already active: %s", args.role)
            return 1
        if args.import_legacy:
            with transaction(engine) as conn:
                print(json.dumps({"imported": import_legacy(conn, legacy.STATE, args.refresh_days)}))
        elif args.seed:
            print(json.dumps(seed(engine, args.refresh_days, role=args.role), ensure_ascii=False))
        elif args.requeue_dead:
            with transaction(engine) as conn:
                print(json.dumps({"requeued": queue.requeue_dead(conn, symbol=args.symbol,
                    kind=args.kind, kinds=ROLE_KINDS[args.role])}))
        else:
            run_worker(engine, args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
