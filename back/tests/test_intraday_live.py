"""验证交易日切换、开市触发和增量推送，样本不写入实际数据库。"""

from copy import deepcopy
from datetime import datetime
import unittest
from unittest.mock import patch

from app.core.trading_session import collection_window, observed_quote_age, session_context
from app.api.intraday_routes import intraday_delta
from app.repositories.market_repository import reconcile_index_quote
from market_data import _intraday_payload


def moment(value):
    """测试时间统一显式指定北京时间。"""
    return datetime.fromisoformat(value + "+08:00")


class IntradayLiveTests(unittest.TestCase):
    @patch("app.modules.quotes.intraday_repository.previous_close", return_value=42)
    @patch("app.modules.quotes.delayed_snapshot_repository.published_previews")
    @patch("app.entrypoints.api.market_routes._intraday_payload")
    def test_detail_quote_preview(self, intraday, previews, previous):
        """只有显式请求且没有完整分钟线时才使用采样，不改变已有图表的返回格式。"""
        from app.entrypoints.api.market_routes import stock_bars

        symbol = "SSE:600036"
        data = {"bars": [], "session_date": "2026-11-06", "market": "CN", "ohlc_available": False}
        intraday.side_effect = lambda *_, **kwargs: {"data": deepcopy(data)}
        points = [{"time": "2026-11-06T14:31:36+08:00", "value": 42.1},
                  {"time": "2026-11-06T14:32:32+08:00", "value": 42.2}]
        previews.return_value = {symbol: points}
        self.assertNotIn("quote_points", stock_bars(symbol, "1m", "none")["data"])
        previews.assert_not_called()
        result = stock_bars(symbol, "1m", "none", include_preview=True)
        self.assertEqual(result["data"]["quote_points"], points)
        self.assertEqual(result["data"]["previous_close"], 42)
        self.assertEqual(result["data"]["bars"], [])
        self.assertFalse(result["data"]["ohlc_available"])
        self.assertEqual(result["as_of"], points[-1]["time"])
        data["bars"] = [{"time": points[0]["time"], "close": 42.1}]
        self.assertNotIn("quote_points", stock_bars(symbol, "1m", "none", include_preview=True)["data"])
        previews.assert_called_once()
        previous.assert_called_once()

    @patch("app.modules.quotes.delayed_snapshot_repository.market_rows")
    def test_detail_published_close(self, market_rows):
        """盘中数据、刚刚收盘的记录以及其他证券的行情都不能冒充已发布收盘。"""
        from app.modules.quotes.delayed_snapshot_repository import published_stock_close

        now = moment("2026-11-06T15:15:00")
        stock = {"symbol": "SSE:600036"}
        for symbol, stamp in [
            ("SSE:600036", "14:59:59"),
            ("SSE:600036", "15:00:01"),
            ("SSE:600000", "15:00:00"),
        ]:
            row = {"symbol": symbol, "as_of": f"2026-11-06T{stamp}+08:00"}
            market_rows.return_value = (now.date(), [row], {})
            self.assertIsNone(published_stock_close(stock, now))
        eligible = {**stock, "as_of": "2026-11-06T15:00:00+08:00", "price": 42}
        market_rows.return_value = (now.date(), [eligible], {})
        self.assertEqual(published_stock_close(stock, now), eligible)

    def test_mover_preview_release_boundary(self):
        """预览仅保留同日已满十五分钟的有效报价，并按时间去重排序。"""
        from app.modules.quotes.delayed_snapshot_repository import _preview_points

        now = moment("2026-11-06T10:00:00")
        symbol = "SSE:688798"
        points = _preview_points([
            (symbol, "2026-11-06T09:45:00+08:00", "65"),
            (symbol, "2026-11-06T09:31:00+08:00", "60"),
            (symbol, "2026-11-06T09:45:00+08:00", "66"),
            (symbol, "2026-11-06T09:45:01+08:00", "67"),
            (symbol, "2026-11-05T09:40:00+08:00", "55"),
            (symbol, "2026-11-06T09:35:00+08:00", "NaN"),
            (symbol, "2026-11-06T09:38:00", "61"),
        ], now.date(), now)
        self.assertEqual([point["value"] for point in points[symbol]], [60, 66])

    @patch("app.modules.quotes.intraday_repository.previous_close", return_value=10)
    @patch("app.modules.quotes.intraday_repository.get_intraday_bars")
    def test_index_day_view_preserves_both_sessions(self, read, _close):
        """总览保留早盘和午盘，默认视图仍分时段，午休与未来数据均不进入全天图。"""
        read.return_value = [
            {"time": f"2026-11-06T{clock}:00+08:00", "close": 10.5}
            for clock in ("09:31", "11:30", "12:15", "13:01", "13:10")
        ]
        with patch("app.modules.quotes.intraday_repository.shanghai_now", return_value=moment("2026-11-06T13:05:00")):
            day = _intraday_payload("index", "SSE:000001", full_day=True)["data"]
            session = _intraday_payload("index", "SSE:000001")["data"]
        self.assertEqual([bar["time"][11:16] for bar in day["bars"]], ["09:31", "11:30", "13:01"])
        self.assertIsNone(day["active_session"])
        self.assertEqual(session["active_session"]["name"], "afternoon")
        self.assertEqual([bar["time"][11:16] for bar in session["bars"]], ["13:01"])

    @patch("app.modules.quotes.intraday_repository.previous_close", return_value=42)
    @patch("app.modules.quotes.intraday_repository.get_intraday_bars")
    def test_stock_day_release(self, read, _close):
        """全天模式跨午休且只发布十五分钟前的股票分钟线。"""
        read.return_value = [
            {"time": f"2026-11-06T{clock}:00+08:00", "close": 42}
            for clock in ("09:31", "11:30", "12:15", "13:01", "13:02")
        ]
        with patch("app.modules.quotes.intraday_repository.shanghai_now", return_value=moment("2026-11-06T13:16:00")):
            result = _intraday_payload("stock", "SSE:600036", full_day=True)
            session = _intraday_payload("stock", "SSE:600036")["data"]
        self.assertEqual([b["time"][11:16] for b in result["data"]["bars"]], ["09:31", "11:30", "13:01"])
        self.assertEqual(result["delay_seconds"], 900)
        self.assertEqual(len(session["bars"]), 1)

    def test_closed_watch_skips_complete_session(self):
        """周末仅回填缺失股票，连续检查不重复发起请求。"""
        import asyncio
        from app.modules.quotes import intraday

        rows = [{"time": f"2026-11-06T{clock}:00+08:00"} for clock in ("09:31", "15:00")]
        with patch.object(intraday, "shanghai_now", return_value=moment("2026-11-07T12:00:00")), \
             patch.object(intraday, "_stock_attempts", {}), \
             patch.object(intraday, "watched_symbols", return_value=["SSE:600036", "SSE:600000"]), \
             patch("app.modules.quotes.intraday_repository.get_intraday_bars", side_effect=[rows, [], rows]), \
             patch.object(intraday, "sync_intraday_data") as sync:
            asyncio.run(intraday.sync_watched_stocks())
            sync.assert_awaited_once_with(symbols=["SSE:600000"], scope="stock")
            asyncio.run(intraday.sync_watched_stocks())
            self.assertEqual(sync.await_args.kwargs["symbols"], [])

    def test_quote_age_excludes_lunch_and_after_close(self):
        # 延时只包含同一盘中时段，午休或收盘时间不会算进延时。
        symbol = "SSE:000001"
        self.assertEqual(observed_quote_age(
            symbol, moment("2026-11-06T10:00:00"), moment("2026-11-06T10:03:04"),
        ), 184)
        self.assertIsNone(observed_quote_age(
            symbol, moment("2026-11-06T11:29:00"), moment("2026-11-06T13:01:00"),
        ))
        self.assertIsNone(observed_quote_age(
            symbol, moment("2026-11-06T14:59:00"), moment("2026-11-06T15:01:00"),
        ))

    """上一时段只在日历允许时显示，开盘后绝不回退昨天。"""

    def test_calendar_preopen_weekend_holiday_and_half_day(self):
        """包含非周末节假日和香港半日市，不能只按星期判断。"""
        self.assertEqual(session_context("SSE:000001", moment("2026-11-06T09:20:00"))["session_date"], "2026-11-05")
        self.assertEqual(session_context("SSE:000001", moment("2026-11-07T10:00:00"))["session_date"], "2026-11-06")
        self.assertEqual(session_context("SSE:000001", moment("2026-10-01T10:00:00"))["session_date"], "2026-09-30")
        self.assertFalse(collection_window("SSE:000001", moment("2026-10-01T10:00:00")))
        self.assertFalse(collection_window("SSE:000001", moment("2026-11-06T12:00:00")))
        self.assertTrue(collection_window("HKEX:00700", moment("2026-11-06T11:45:00")))
        self.assertFalse(collection_window("HKEX:00700", moment("2026-12-24T13:30:00")))
        self.assertTrue(collection_window("SSE:000001", moment("2026-11-06T09:30:05")))

    @patch("app.repositories.intraday_repository.previous_close", return_value=10)
    @patch("app.repositories.intraday_repository.get_intraday_bars")
    def test_previous_day_allowed_before_open_but_rejected_after_open(self, read, _close):
        """同一批昨天数据在开盘前允许，开盘后必须清空。"""
        read.return_value = [{"time": "2026-11-05T14:03:00+08:00", "open": 10, "high": 11, "low": 9, "close": 10.5}]
        with patch("app.repositories.intraday_repository.shanghai_now", return_value=moment("2026-11-06T09:20:00")):
            before = _intraday_payload("index", "SSE:000001")
        self.assertEqual(before["data"]["display_mode"], "previous_session")
        self.assertEqual(before["data"]["active_session"]["name"], "afternoon")
        self.assertEqual(len(before["data"]["bars"]), 1)
        with patch("app.repositories.intraday_repository.shanghai_now", return_value=moment("2026-11-06T09:30:05")):
            after = _intraday_payload("index", "SSE:000001")
        self.assertEqual(after["data"]["bars"], [])
        self.assertEqual(after["data"]["whitespace"], [])
        self.assertEqual(after["data"]["display_mode"], "today")

    @patch("app.repositories.intraday_repository.previous_close", return_value=10)
    @patch("app.repositories.intraday_repository.get_intraday_bars")
    def test_future_minutes_are_not_drawn(self, read, _close):
        """当前分钟之外的未来记录不能提前绘制。"""
        read.return_value = [{"time": "2026-11-06T10:01:00+08:00", "close": 10.5}]
        with patch("app.repositories.intraday_repository.shanghai_now", return_value=moment("2026-11-06T10:00:00")):
            self.assertEqual(_intraday_payload("stock", "SSE:600036")["data"]["bars"], [])

    def test_incremental_events_include_corrections_and_reset(self):
        """抓取时间变化不重复推送，价格修订、新分钟和跨会话重置均可观察。"""
        payload = {"data_mode": "live", "data": {"session_date": "2026-11-06", "active_session": {"name": "morning"}, "bars": [{"time": "2026-11-06T09:30:00+08:00", "close": 10}]}}
        event, _, state = intraday_delta(payload, None)
        self.assertEqual(event, "snapshot")
        unchanged = deepcopy(payload)
        unchanged["data"]["bars"][0]["fetched_at"] = "different fetch time"
        self.assertIsNone(intraday_delta(unchanged, state)[0])
        payload["data"]["bars"].append({"time": "2026-11-06T09:31:00+08:00", "close": 11})
        event, changed, state = intraday_delta(payload, state)
        self.assertEqual(event, "update")
        self.assertEqual(len(changed["data"]["bars"]), 1)
        payload["data"]["bars"][0]["close"] = 10.25
        self.assertEqual(intraday_delta(payload, state)[1]["data"]["bars"][0]["close"], 10.25)
        payload["data"]["session_date"] = "2026-11-07"
        payload["data"]["bars"] = []
        self.assertEqual(intraday_delta(payload, state)[0], "snapshot")

    def test_closed_index_uses_verified_close_instead_of_stale_snapshot(self):
        """复现用户发现的深证成指差异：11:29 快照不能当成昨收。"""
        quote = {"symbol": "SZSE:399001", "price": 11490.15, "change_percent": 1.36,
                 "fetched_at": moment("2026-11-05T11:29:54")}
        daily = [{"time": "2026-11-05", "close": 11471.0938}, {"time": "2026-11-04", "close": 11335.6865}]
        minute = {"time": "2026-11-05T11:20:00+08:00", "close": 11480}
        result = reconcile_index_quote(quote, daily, minute, moment("2026-11-06T09:20:00"))
        self.assertEqual(round(result["price"], 2), 11471.09)
        self.assertEqual(round(result["change_percent"], 2), 1.19)
        self.assertEqual(result["quote_kind"], "close")
        self.assertEqual(result["as_of"], "2026-11-05T15:00:00+08:00")

    def test_today_index_minute_uses_yesterday_close_as_baseline(self):
        """今日分时必须使用昨日收盘基准，不能拿前日或同日首分钟计算。"""
        quote = {"symbol": "SZSE:399001", "price": 11490.15, "fetched_at": moment("2026-11-05T11:29:54")}
        daily = [{"time": "2026-11-05", "close": 11471.0938}, {"time": "2026-11-04", "close": 11335.6865}]
        minute = {"time": "2026-11-06T09:31:00+08:00", "close": 11044.561}
        result = reconcile_index_quote(quote, daily, minute, moment("2026-11-06T09:32:00"))
        self.assertEqual(result["price"], 11044.561)
        self.assertEqual(round(result["change_percent"], 2), -3.72)
        self.assertEqual(result["quote_kind"], "intraday")


class IndexQuoteRefreshTests(unittest.IsolatedAsyncioTestCase):
    """整组现货刷新不依赖用户当前选择的指数。"""

    async def test_all_markets_refresh_without_selection_and_skip_closed_market(self):
        """开市刷新两地全部报价；休市不访问来源。"""
        from unittest.mock import AsyncMock
        from app.jobs.intraday_sync import sync_index_quotes

        source = AsyncMock(return_value=("测试来源", "test", [{"symbol": "测试样本"}]))
        with patch("app.jobs.intraday_sync.trading_window", return_value=True), \
             patch("app.jobs.intraday_sync.fetch_indices", source), \
             patch("app.jobs.intraday_sync.save_indices", side_effect=lambda rows, *_: len(rows)), \
             patch("app.jobs.market_sync._write_sync_log"):
            self.assertEqual(await sync_index_quotes(), {"CN": 1, "HKEX": 1})
        self.assertEqual({call.args[0] for call in source.await_args_list}, {"CN", "HKEX"})
        source.reset_mock()
        with patch("app.jobs.intraday_sync.trading_window", return_value=False), \
             patch("app.jobs.intraday_sync.fetch_indices", source):
            self.assertEqual(await sync_index_quotes(), {"CN": 0, "HKEX": 0})
        source.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
