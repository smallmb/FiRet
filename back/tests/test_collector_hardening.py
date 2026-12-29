"""Offline regression tests for collector resource and temporal boundaries."""
import asyncio
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from app.core.trading_session import completed_daily_date
from app.integrations.akshare import client
from app.jobs import intraday_sync, news_sync, market_sync

TZ = ZoneInfo("Asia/Shanghai")


class TradingBoundaryTests(unittest.TestCase):
    def test_daily_only_after_settlement(self):
        self.assertEqual(completed_daily_date("SSE:600519", datetime(2026, 11, 24, 12, tzinfo=TZ)), date(2026, 11, 23))
        self.assertEqual(completed_daily_date("SSE:600519", datetime(2026, 11, 24, 15, 14, tzinfo=TZ)), date(2026, 11, 23))
        self.assertEqual(completed_daily_date("SSE:600519", datetime(2026, 11, 24, 15, 15, tzinfo=TZ)), date(2026, 11, 24))
        self.assertEqual(completed_daily_date("HKEX:00700", datetime(2026, 11, 24, 16, 14, tzinfo=TZ)), date(2026, 11, 23))

    def test_delayed_stock_close_and_lunch_tail(self):
        self.assertTrue(intraday_sync.delayed_stock_window("SSE:600519", datetime(2026, 11, 24, 15, 15, tzinfo=TZ)))
        self.assertTrue(intraday_sync.delayed_stock_window("SSE:600519", datetime(2026, 11, 24, 11, 45, tzinfo=TZ)))
        self.assertFalse(intraday_sync.delayed_stock_window("SSE:600519", datetime(2026, 11, 24, 15, 20, tzinfo=TZ)))
        self.assertFalse(intraday_sync.delayed_stock_window("SSE:600519", datetime(2026, 11, 22, 10, tzinfo=TZ)))

    def test_rotation_services_all_symbols(self):
        with patch.object(intraday_sync, "_rotation_cursor", 0):
            symbols = [str(i) for i in range(9)]
            batches = [intraday_sync.rotate_symbols(symbols, limit=4) for _ in range(3)]
            self.assertEqual(set().union(*map(set, batches)), set(symbols))
            self.assertTrue(all(len(batch) == 4 for batch in batches))


class NewsBoundaryTests(unittest.TestCase):
    def test_local_authority(self):
        self.assertEqual(news_sync.local_feed_url("http://127.0.0.1:1200/", "/rss"), "http://127.0.0.1:1200/rss")
        for bad in ["http://localhost:1200@evil.example", "http://localhost:1200/path", "https://localhost:1200", "http://localhost:1200?x=1"]:
            with self.subTest(url=bad), self.assertRaises(ValueError):
                news_sync.local_feed_url(bad, "/rss")

    def test_stream_bound(self):
        from unittest.mock import MagicMock
        response = MagicMock()
        response.headers = {"content-type": "application/xml"}
        response.iter_bytes.return_value = iter([b"a" * 8, b"b" * 8])
        context = MagicMock()
        context.__enter__.return_value = response
        with patch.object(news_sync.httpx, "stream", return_value=context):
            with self.assertRaisesRegex(ValueError, "too large"):
                news_sync.fetch_feed("http://localhost:1200/rss", max_bytes=10)


class WorkerTests(unittest.IsolatedAsyncioTestCase):
    async def run_script(self, script, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "worker.py"
            file.write_text(script, encoding="utf-8")
            with patch.object(client, "WORKER_PATH", file):
                return await client.request("test", **kwargs)

    async def test_valid_worker(self):
        result = await self.run_script("import json, sys; sys.stdin.read(); print(json.dumps(dict(ok=True, records=[])))")
        self.assertEqual(result["records"], [])

    async def test_non_object_response(self):
        with self.assertRaisesRegex(RuntimeError, "invalid response"):
            await self.run_script("print('[]')")

    async def test_oversized_worker_output(self):
        with patch.object(client, "MAX_OUTPUT_BYTES", 1024):
            with self.assertRaisesRegex(RuntimeError, "size limit"):
                await self.run_script("print('x' * 1000000)")

    async def test_cancellation_releases_slot(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "worker.py"
            file.write_text("import time; time.sleep(60)", encoding="utf-8")
            with patch.object(client, "WORKER_PATH", file):
                task = asyncio.create_task(client.request("test"))
                await asyncio.sleep(0.4)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await asyncio.wait_for(task, 7)
        acquired = [client._WORKER_SLOTS.acquire(blocking=False) for _ in range(4)]
        try:
            self.assertTrue(all(acquired))
        finally:
            for ok in acquired:
                if ok:
                    client._WORKER_SLOTS.release()


class CollectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_empty_source_is_not_success(self):
        from unittest.mock import AsyncMock, Mock
        fetch = AsyncMock(return_value=("source", "api", []))
        save = Mock()
        with patch.object(market_sync, "_write_sync_log") as log:
            self.assertEqual(await market_sync._run_collection("test", fetch, save), [])
            save.assert_not_called()
            self.assertEqual(log.call_args.args[1], "empty")


class RepositoryQualityTests(unittest.TestCase):
    def test_rejects_bad_price_volume_and_duplicates(self):
        from app.repositories.market_repository import _validated_quotes
        valid = {"symbol": "SSE:600519", "market": "SSE", "price": 100, "volume": 10}
        rows = [valid, dict(valid, price=101), dict(valid, symbol="bad1", price="NaN"),
                dict(valid, symbol="bad2", price="oops"), dict(valid, symbol="bad3", volume=-1)]
        self.assertEqual(_validated_quotes(rows), [dict(valid, price=101)])

    def test_daily_required_prices_cannot_be_fabricated(self):
        from app.repositories.market_repository import _bar_row
        from datetime import timezone
        kwargs = {"currency": "CNY", "provider": "test", "source_api": "test",
                  "now": datetime.now(timezone.utc)}
        valid = {"time": "2026-11-23", "open": 100, "high": 105, "low": 99,
                 "close": 103, "volume": 10, "turnover": 1000}
        self.assertIsNotNone(_bar_row("SSE:600519", valid, **kwargs))
        for row in [dict(valid, close="bad"), dict(valid, open=0), dict(valid, high="Infinity"), dict(valid, volume=-1)]:
            self.assertIsNone(_bar_row("SSE:600519", row, **kwargs))

    def test_unique_keys_before_upsert(self):
        from app.repositories.market_repository import _unique_rows
        rows = [{"symbol": "A", "date": 1, "value": 2},
                {"symbol": "A", "date": 2, "value": 3},
                {"symbol": "A", "date": 1, "value": 4}]
        self.assertEqual(_unique_rows(rows, ("symbol", "date")), [rows[2], rows[1]])


class CollectorLockTests(unittest.TestCase):
    def test_unlock_before_return_to_pool(self):
        from unittest.mock import MagicMock
        from app.core import collector_lock as module
        engine = MagicMock()
        connection = engine.connect.return_value
        connection.scalar.side_effect = [True, True]
        with patch.object(module, "get_engine", return_value=engine):
            with module.collector_lock(1) as acquired:
                self.assertTrue(acquired)
        self.assertEqual(connection.scalar.call_count, 2)
        self.assertIn("pg_advisory_unlock", str(connection.scalar.call_args.args[0]))
        connection.close.assert_called_once()
        connection.invalidate.assert_not_called()

    def test_failed_unlock_invalidates_connection(self):
        from unittest.mock import MagicMock
        from app.core import collector_lock as module
        engine = MagicMock()
        connection = engine.connect.return_value
        connection.scalar.side_effect = [True, RuntimeError("lost connection")]
        with patch.object(module, "get_engine", return_value=engine):
            with module.collector_lock(1):
                pass
        connection.invalidate.assert_called_once()
        connection.close.assert_called_once()
