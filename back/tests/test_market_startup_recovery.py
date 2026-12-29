"""验证主源约束、启动开关和分时补采边界。"""
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.adapters.akshare.timestamped_quotes import fetch_timestamped_quotes
from app.entrypoints.api.collector_routes import router
from app.modules.quotes import recovery
from app.modules.quotes.delayed_snapshot import source_window
from app.modules.quotes.eod import recent_sessions
from app.modules.quotes.intraday_repository import SHANGHAI, save_intraday_bars


class StartupTests(IsolatedAsyncioTestCase):
    def test_local_settings(self):
        """首次使用默认开，关闭后持久化，写入必须来自本机设置页。"""
        app = FastAPI()
        app.include_router(router)
        client = TestClient(app, client=("127.0.0.1", 1000))
        url = "/api/v1/collectors/recovery"
        headers = {"Origin": "http://127.0.0.1:5174", "X-FiReT-Settings": "1"}
        with TemporaryDirectory() as root, patch.object(recovery, "DISABLED_FILE", Path(root) / "disabled"):
            self.assertEqual(client.get(url).json(), {"enabled": True})
            self.assertEqual(client.put(url, json={"enabled": False}).status_code, 403)
            self.assertEqual(client.put(url, headers=headers, json={"enabled": "false"}).status_code, 422)
            for value in (False, True):
                self.assertEqual(client.put(url, headers=headers, json={"enabled": value}).status_code, 200)
                self.assertEqual(client.get(url).json(), {"enabled": value})
                self.assertEqual(recovery.DISABLED_FILE.exists(), not value)

    def test_release_window(self):
        """跨周末只补交易日，股票和指数使用各自的时间上限。"""
        now = datetime(2026, 12, 14, 10, 0, tzinfo=SHANGHAI)
        bars = [{"time": "2026-12-" + stamp + ":00+08:00"} for stamp in
                ("09T10:00", "10T10:00", "11T10:00", "12T10:00", "14T09:45", "14T09:46", "14T10:01")]
        self.assertEqual(recovery.released_bars("stock", "SSE:603993", bars, now), bars[1:3] + bars[4:5])
        self.assertEqual(recovery.released_bars("index", "HKEX:HSI", bars, now), bars[1:3] + bars[4:6])
        self.assertEqual([d.day for d in recent_sessions("SSE:603993", now)], [11, 10, 9])
        self.assertEqual(save_intraday_bars("stock", "SZSE:300750", [{"close": 1}], "test", "test"), 0)

    def test_source_clock(self):
        """港股时间戳延后，午休及收盘后仍可采集主源最后一批。"""
        now = datetime(2026, 12, 17, 9, 32, tzinfo=SHANGHAI)
        self.assertTrue(source_window("SSE:603993", now))
        self.assertFalse(source_window("HKEX:00700", now))
        self.assertTrue(source_window("HKEX:00700", now.replace(minute=46)))
        self.assertTrue(source_window("HKEX:00700", now.replace(hour=16, minute=10)))
        self.assertFalse(source_window("HKEX:00700", now.replace(hour=16, minute=17)))

    async def test_queue_retries_and_pause(self):
        """一个失败标的不能阻塞下批，关闭后不再发请求。"""
        worker = recovery.MinuteRecovery("index")
        self.assertNotIn("CSI:930050", recovery.primary_index_symbols())
        with patch.object(recovery, "recovery_enabled", return_value=True) as enabled, \
             patch.object(recovery, "primary_index_symbols", return_value=["a", "b", "c"]), \
             patch.object(recovery, "recover_minutes", side_effect=[None, 0, 2, None, None]) as collect:
            await worker.run_batch()
            self.assertEqual(collect.await_count, 2)
            await worker.run_batch()
            await worker.run_batch()
            self.assertEqual([call.args[1] for call in collect.await_args_list], ["a", "b", "c", "a", "a"])
            self.assertFalse(worker.queue)
            enabled.return_value = False
            await worker.run_batch()
            self.assertFalse(worker.initialized)
            self.assertEqual(collect.await_count, 5)

    async def test_no_extra_snapshot_request(self):
        """腾讯部分返回时，不向第二个来源补发剩余股票。"""
        client = AsyncMock()
        from httpx import Request, Response
        client.get.return_value = Response(200, request=Request("GET", "https://qt.gtimg.cn/"), content=b"")
        with patch("app.adapters.akshare.timestamped_quotes.parse_tencent_quotes", return_value=[{"symbol": "SSE:603993"}]):
            rows = await fetch_timestamped_quotes(["SSE:603993", "SZSE:300750"], client=client)
        self.assertEqual(len(rows[0][2]), 1)
        client.get.assert_awaited_once_with("https://qt.gtimg.cn/q=sh603993,sz300750")
