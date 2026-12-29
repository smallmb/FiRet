"""Role routing, scheduler ownership and compatibility regression tests."""
import argparse
from datetime import datetime, date, timedelta, timezone
import unittest
from unittest.mock import AsyncMock, Mock, patch

import pandas as pd
import sqlalchemy as sa
from sqlalchemy.schema import CreateTable

from app.collectors import task_queue as queue
from app.collectors.roles import ROLE_KINDS
from app.collectors.market import scheduler, sync, intraday
from app.collectors.stock.eod import completed_snapshot_rows
from app.collectors.technical import compute
from app.core.database import get_engine
from app.models.collector_task import collector_task
from app.services.technical_service import calculate


class RoleTests(unittest.TestCase):
    def test_legacy_imports_point_to_same_module(self):
        from app.jobs import market_sync, news_sync
        from app.collectors.news import collector
        from scripts import run_fundamentals_queue
        from app.collectors.company import queue_worker
        self.assertIs(market_sync, sync)
        self.assertIs(news_sync, collector)
        self.assertIs(run_fundamentals_queue, queue_worker)

    def test_scheduler_jobs_do_not_cross_roles(self):
        args = dict(minutes_only=False, symbols="", adjust=None, years=5, quotes_only=False)
        for role in ("stock", "index", "all"):
            with patch("apscheduler.schedulers.blocking.BlockingScheduler.start"):
                from apscheduler.schedulers.blocking import BlockingScheduler
                sched = BlockingScheduler(timezone="Asia/Shanghai")
                with patch("apscheduler.schedulers.blocking.BlockingScheduler", return_value=sched):
                    self.assertEqual(scheduler.run_scheduler(argparse.Namespace(scope=role, **args)),0)
                jobs = {job.id for job in sched.get_jobs()}
                self.assertEqual("market-index-quote-sync" in jobs, role != "stock")
                self.assertEqual("stock-latest-day-catchup" in jobs, role != "index")
                self.assertEqual("stock-eod-quote-CN" in jobs, role != "index")
                self.assertNotIn("market-breadth-cn-delayed", jobs)

    def test_company_and_technical_queues_have_exclusive_claims(self):
        self.assertFalse(ROLE_KINDS["company"] & ROLE_KINDS["technical"])
        with get_engine().connect() as conn:
            tx = conn.begin()
            try:
                ddl = str(CreateTable(collector_task).compile(dialect=conn.dialect))
                conn.exec_driver_sql(ddl.replace("CREATE TABLE","CREATE TEMP TABLE",1))
                now = queue.db_now(conn)-timedelta(seconds=1)
                rows = [dict(symbol="SSE:600519",kind=kind,market="CN",priority=i,next_run_at=now)
                        for i,kind in enumerate(("profile","technical"))]
                queue.enqueue(conn, rows)
                technical = queue.claim(conn,kinds=ROLE_KINDS["technical"])
                company = queue.claim(conn,kinds=ROLE_KINDS["company"])
                self.assertEqual(technical["kind"],"technical")
                self.assertEqual(company["kind"],"profile")
                self.assertIsNone(queue.claim(conn,kinds=ROLE_KINDS["technical"]))
                self.assertEqual(queue.summary(conn,kinds=ROLE_KINDS["company"])["tasks"],{"running":1})
            finally:
                tx.rollback()

    def test_technical_compute_reuses_one_bar_read(self):
        data = pd.DataFrame({"close":[100]})
        with patch.object(compute,"get_bars",return_value=data) as read, patch.object(
                compute,"evaluate",return_value={"status":"success"}) as evaluate:
            self.assertEqual(compute.calculate_stock("SSE:600519"),4)
            read.assert_called_once()
            self.assertEqual(evaluate.call_count,4)

    def test_rsi_no_loss_and_flat_series(self):
        for close,expected in [(list(range(100,130)),100.0),([100]*30,50.0)]:
            frame=pd.DataFrame({"open":close,"high":[v+1 for v in close],
                                "low":[v-1 for v in close],"close":close,"volume":[100]*30})
            values={name:value for name,value,_,_ in calculate(frame)}
            self.assertEqual(values["RSI14"],expected)

    def test_eod_filter_rejects_missing_old_or_future_quotes(self):
        now=datetime(2026,11,24,7,20,tzinfo=timezone.utc)
        rows=[{"as_of":stamp} for stamp in (None,"2026-11-23T15:00:00+08:00",
                                           "2026-11-24T15:10:00+08:00","2026-11-24T15:00:00+08:00")]
        self.assertEqual(completed_snapshot_rows(rows,date(2026,11,24),now),[rows[-1]])


class MarketScopeTests(unittest.IsolatedAsyncioTestCase):
    async def test_stock_scope_never_fetches_index(self):
        with patch.object(sync,"_run_collection",new_callable=AsyncMock) as collect, patch.object(sync,"save_index_dimensions") as dimensions, patch.object(sync,"_sync_stock_history",new_callable=AsyncMock,return_value=2):
            result=await sync.sync_market_data(["SSE:600519"],scope="stock")
            collect.assert_not_called()
            dimensions.assert_not_called()
            self.assertEqual(result["stock_bars"],2)
            self.assertEqual(result["index_bars"],0)

    async def test_index_scope_never_fetches_stock(self):
        with patch.object(sync,"_run_collection",new_callable=AsyncMock,return_value=[]), patch.object(sync,"save_index_dimensions"), patch.object(sync,"_sync_stock_history",new_callable=AsyncMock) as stock, patch.object(sync,"_sync_index_history",new_callable=AsyncMock,return_value=1):
            result=await sync.sync_market_data(scope="index")
            stock.assert_not_called()
            self.assertEqual(result["stock_bars"],0)
            self.assertGreater(result["index_bars"],0)
