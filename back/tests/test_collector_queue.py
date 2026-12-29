"""Queue state-machine integration against a transaction-local PostgreSQL temp table."""
import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import sqlalchemy as sa
from dotenv import load_dotenv
from sqlalchemy.schema import CreateTable
from app.collectors import task_queue as q
from app.collectors.source_gate import SourceGate, SourceCoolingDown
from app.core.database import get_engine
from app.integrations.akshare import business, client
from app.models.collector_task import collector_task
from scripts import run_fundamentals_queue as runner

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


class QueuePolicyTests(unittest.TestCase):
    def test_classification(self):
        self.assertEqual(q.classify(3), ("done", 3, None))
        self.assertEqual(q.classify(0), ("empty", 0, None))
        for bad in (True, None, -1, {}, 1.5):
            self.assertEqual(q.classify(bad)[0], "retry")
        self.assertEqual(q.classify({"error":"source timeout"})[2], "source timeout")

    def test_retry_bound_and_refresh_policy(self):
        self.assertLessEqual(q.retry_delay(10000), timedelta(hours=4))
        self.assertEqual(q.refresh_delay("valuation_rows"), timedelta(days=1))
        self.assertEqual(q.refresh_delay("profile"), timedelta(days=30))

    def test_legacy_blocked_resets_retry_budget(self):
        row = dict(symbol="SSE:600519", kind="profile", market="CN", priority=1,
                   status="blocked", attempts=8, rows_written=10, next_try_at="2026-11-25T00:00:00+00:00",
                   completed_at="2026-11-18T00:00:00+00:00", last_started_at=None, last_error="timeout")
        result = runner.legacy_row(row, datetime(2026,11,24,tzinfo=timezone.utc))
        self.assertEqual(result["status"], "retry")
        self.assertEqual(result["attempts"], 0)
        self.assertEqual(result["rows_written"], 10)
        self.assertEqual(result["next_run_at"].day, 25)


class SourceGateTests(unittest.TestCase):
    def test_pacing_and_half_open_probe(self):
        now = [100.0]
        gate = SourceGate(interval=2, threshold=2, cooldown=10, clock=lambda:now[0],
                          sleep=lambda d:now.__setitem__(0,now[0]+d))
        gate.before("a")
        gate.failure("a")
        gate.before("a")
        self.assertEqual(now[0], 102)
        gate.failure("a")
        with self.assertRaises(SourceCoolingDown):
            gate.before("a")
        gate.before("b")  # healthy source unaffected by circuit on a
        gate.success("b")
        now[0] = 112
        gate.before("a")
        with self.assertRaises(SourceCoolingDown):
            gate.before("a")
        gate.success("a")
        gate.before("a")
        self.assertGreaterEqual(now[0], 114)

    def test_business_adapter_shared_execution(self):
        with patch.object(business, "_GATE", SourceGate(interval=0)), patch.object(
                business, "CHILD", "import json,sys; print(json.dumps([json.load(sys.stdin)]))"):
            self.assertEqual(business.fetch("stock_value_em", {"symbol":"600519"}), [{"symbol":"600519"}])
        with patch.object(business, "_GATE", SourceGate(interval=0)), patch.object(
                business, "CHILD", "print('x'*100000)"), patch.object(client, "MAX_OUTPUT_BYTES", 1024):
            with self.assertRaisesRegex(RuntimeError, "size limit"):
                business.fetch("stock_value_em", {})


class PostgresQueueTests(unittest.TestCase):
    def setUp(self):
        self.conn = get_engine().connect()
        self.tx = self.conn.begin()
        ddl = str(CreateTable(collector_task).compile(dialect=self.conn.dialect))
        self.conn.exec_driver_sql(ddl.replace("CREATE TABLE", "CREATE TEMP TABLE", 1))
        # PostgreSQL temp table shadows public.collector_task even if migration already exists.
        self.addCleanup(self.conn.close)
        self.addCleanup(self.tx.rollback)

    def row(self, symbol="SSE:600519", kind="profile", **kwargs):
        return dict(symbol=symbol, kind=kind, market="CN", priority=1,
                    next_run_at=q.db_now(self.conn)-timedelta(seconds=1), **kwargs)

    def test_idempotent_seed_and_success_refresh(self):
        self.assertEqual(q.enqueue(self.conn,[self.row()]),1)
        self.assertEqual(q.enqueue(self.conn,[self.row()]),0)
        task=q.claim(self.conn)
        self.assertIsNotNone(task)
        self.assertEqual(task["attempts"],1)
        self.assertIsNone(q.claim(self.conn))
        self.assertTrue(q.renew(self.conn,task))
        self.assertEqual(q.finish(self.conn,task,7),"done")
        self.assertIsNone(q.finish(self.conn,task,7))
        self.assertIsNone(q.claim(self.conn))
        row=self.conn.execute(sa.select(collector_task)).mappings().one()
        self.assertEqual(row["rows_written"],7)
        self.assertIsNotNone(row["last_success_at"])
        self.conn.execute(sa.update(collector_task).values(next_run_at=q.db_now(self.conn)-timedelta(seconds=1)))
        refreshed=q.claim(self.conn)
        self.assertEqual(refreshed["attempts"],1)
        self.assertEqual(q.finish(self.conn,refreshed,{"error":"down"}),"retry")
        row=self.conn.execute(sa.select(collector_task)).mappings().one()
        self.assertIsNotNone(row["last_success_at"])
        self.assertEqual(row["rows_written"],7)

    def test_crash_reclaim_and_fencing(self):
        q.enqueue(self.conn,[self.row()])
        old=q.claim(self.conn,max_attempts=2)
        self.conn.execute(sa.update(collector_task).values(lease_until=q.db_now(self.conn)-timedelta(seconds=1)))
        new=q.claim(self.conn,max_attempts=2)
        self.assertEqual(new["attempts"],2)
        self.assertNotEqual(old["lease_token"],new["lease_token"])
        self.assertFalse(q.renew(self.conn,old))
        self.assertIsNone(q.finish(self.conn,old,10))
        self.assertEqual(q.finish(self.conn,new,{"error":"timeout"},max_attempts=2),"dead")
        self.assertIsNone(q.claim(self.conn))
        self.assertEqual(q.requeue_dead(self.conn,symbol=old["symbol"]),1)
        self.assertEqual(q.claim(self.conn)["attempts"],1)

    def test_open_circuit_does_not_spend_attempt(self):
        q.enqueue(self.conn,[self.row()])
        task=q.claim(self.conn,max_attempts=1)
        self.assertEqual(q.finish(self.conn,task,{"error":"SourceCoolingDown: source circuit open"},
                                 max_attempts=1),"retry")
        row=self.conn.execute(sa.select(collector_task)).mappings().one()
        self.assertEqual(row["attempts"],0)
        self.assertIsNone(q.claim(self.conn,max_attempts=1))

    def test_expired_final_attempt_quarantined(self):
        q.enqueue(self.conn,[self.row()])
        q.claim(self.conn,max_attempts=1)
        self.conn.execute(sa.update(collector_task).values(lease_until=q.db_now(self.conn)-timedelta(seconds=1)))
        self.assertIsNone(q.claim(self.conn,max_attempts=1))
        self.assertEqual(q.summary(self.conn)["tasks"],{"dead":1})

    def test_legacy_import_twice_preserves_progress(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"legacy.sqlite3"
            con=sqlite3.connect(path)
            con.execute("""CREATE TABLE crawl_task(symbol TEXT,kind TEXT,market TEXT,priority INT,status TEXT,
                attempts INT,rows_written INT,next_try_at TEXT,completed_at TEXT,last_error TEXT,last_started_at TEXT)""")
            con.execute("INSERT INTO crawl_task VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                ("SSE:600519","profile","CN",1,"done",1,8,"","2026-11-23T00:00:00+00:00",None,None))
            con.commit()
            con.close()
            self.assertEqual(runner.import_legacy(self.conn,path,30),1)
            self.assertEqual(runner.import_legacy(self.conn,path,30),0)
            self.assertEqual(self.conn.scalar(sa.select(q.C.rows_written)),8)
            self.assertEqual(self.conn.scalar(sa.select(q.C.status)),"done")


class AdditionalCollectorTests(unittest.TestCase):
    def test_monitoring_endpoint_does_not_require_migration(self):
        from fastapi.testclient import TestClient
        from main import app
        with TestClient(app) as client:
            response = client.get("/api/v1/collectors/health?hours=1")
            self.assertEqual(response.status_code, 200, response.text[:200])
            body = response.json()
            self.assertEqual(body["window_hours"], 1)
            self.assertIn("configured", body["fundamentals_queue"])
            self.assertIn("runs", body)
            self.assertEqual(client.get("/api/v1/collectors/health?hours=169").status_code, 422)

    def test_financial_upsert_deduplicates_and_preserves_missing_fields(self):
        from sqlalchemy.orm import DeclarativeBase, mapped_column, Session
        from app.jobs.business_sync import upsert

        class TestBase(DeclarativeBase):
            pass

        class Record(TestBase):
            __tablename__ = "collector_test_financial"
            __table_args__ = {"prefixes": ["TEMPORARY"]}
            symbol = mapped_column(sa.String(20), primary_key=True)
            metric = mapped_column(sa.Integer, nullable=True)
            other = mapped_column(sa.Integer, nullable=True)

        with get_engine().connect() as conn:
            tx = conn.begin()
            try:
                Record.__table__.create(conn)
                with Session(bind=conn) as session:
                    self.assertEqual(upsert(session, Record, [
                        {"symbol":"A","metric":1,"other":7},
                        {"symbol":"A","metric":2},
                        {"symbol":"B","metric":4},
                    ], ["symbol"]), 2)
                    self.assertEqual(upsert(session, Record, [{"symbol":"A","metric":3}], ["symbol"]), 1)
                    self.assertEqual(tuple(session.execute(sa.select(Record.metric,Record.other)
                        .where(Record.symbol=="A")).one()), (3,7))
            finally:
                tx.rollback()

    def test_legacy_refresh_due_even_with_pending_tasks(self):
        from scripts import full_market_fundamentals as legacy
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"state.sqlite3"
            with patch.multiple(legacy, VAR=Path(tmp), STATE=path, LOGDIR=Path(tmp)/"logs"):
                con=legacy.init()
                try:
                    con.executemany("INSERT INTO crawl_task(symbol,kind,market,priority,status,completed_at) VALUES(?,?,?,?,?,?)",[
                        ("A","profile","CN",1,"done",legacy.iso(legacy.utcnow()-timedelta(days=40))),
                        ("B","profile","CN",2,"pending",None),
                    ])
                    con.commit()
                    self.assertEqual(legacy.refresh_due(con,30),1)
                    self.assertEqual(legacy.stats(con),{"pending":2})
                finally:
                    con.close()
