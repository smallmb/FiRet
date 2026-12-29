"""验证研究指数的发布边界和昨收口径。"""

from datetime import datetime, date
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock

from app.modules.quotes.models import MainlandIndexDailyBar, MainlandIndexIntradayBar
from app.modules.quotes.published_indices import _published_index
from app.modules.quotes.trading_calendar import SHANGHAI
from app.modules.chart_copilot import build_request


def moment(day, hour, minute=0):
    """构造上海时区的测试时间。"""
    return datetime(2026, 12, day, hour, minute, tzinfo=SHANGHAI)


def bar(day, price, hour=15, minute=0):
    """构造包含来源的分钟或日线记录。"""
    return SimpleNamespace(trade_date=date(2026, 12, day), close=price, bar_time=moment(day, hour, minute),
                           fetched_at=moment(day, 16), provider="测试来源", source_api="测试接口")


class PublishedIndexTests(TestCase):
    def setUp(self):
        self.dimension = SimpleNamespace(symbol="SSE:000001", display_name="上证综合指数", name="上证指数")
        self.session = MagicMock()

    def test_selects_before_cutoff_and_uses_previous_session_close(self):
        minute = bar(29, 101, 9, 45)
        previous = bar(28, 100)
        self.session.scalar.side_effect = [minute, previous]
        self.session.scalars.return_value.all.return_value = []
        result = _published_index(self.session, self.dimension, MainlandIndexIntradayBar,
                                  MainlandIndexDailyBar, moment(29, 10))
        statement = self.session.scalar.call_args_list[0].args[0]
        self.assertIn(moment(29, 9, 45), statement.compile().params.values())
        self.assertAlmostEqual(result["change_percent"], 1)
        self.assertEqual(result["previous_session"], "2026-12-28")
        self.assertFalse(result["is_stale"])

    def test_uses_closing_minute_when_daily_baseline_is_missing(self):
        self.session.scalar.side_effect = [bar(29, 101, 9, 40), None, bar(28, 100)]
        self.session.scalars.return_value.all.return_value = []
        result = _published_index(self.session, self.dimension, MainlandIndexIntradayBar,
                                  MainlandIndexDailyBar, moment(29, 10))
        self.assertAlmostEqual(result["change_percent"], 1)

    def test_does_not_use_older_daily_as_previous_close(self):
        self.session.scalar.side_effect = [bar(29, 101, 9, 35), None, None]
        self.session.scalars.return_value.all.return_value = [bar(25, 90)]
        result = _published_index(self.session, self.dimension, MainlandIndexIntradayBar,
                                  MainlandIndexDailyBar, moment(29, 10))
        self.assertIsNone(result["change_percent"])
        self.assertTrue(result["is_stale"])

    def test_rejects_incomplete_daily_and_handles_no_data(self):
        incomplete = bar(28, 100)
        incomplete.fetched_at = moment(28, 14)
        self.session.scalar.return_value = None
        self.session.scalars.return_value.all.return_value = [incomplete]
        self.assertIsNone(_published_index(self.session, self.dimension, MainlandIndexIntradayBar,
                                           MainlandIndexDailyBar, moment(29, 10)))

    def test_market_overview_starts_with_market_tool(self):
        request = build_request({"page": {"path": "/markets/china/", "title": "中国市场"},
            "skill_id": "market-overview", "messages": [
                {"role": "user", "parts": [{"type": "text", "text": "概述当前市场表现和主要驱动因素。"}]}]})
        self.assertTrue(request["research"]["require_tool"])
        self.assertEqual(request["research"]["first_tool"], "market_snapshot")
        self.assertEqual(request["research"]["context"]["market"], "CN")

    def test_market_scope_follows_explicit_comparison(self):
        request = build_request({"page": {"path": "/markets/china/", "title": "中国市场"},
            "messages": [{"role": "user", "parts": [{"type": "text", "text": "比较 A股和港股的市场表现"}]}]})
        self.assertEqual(request["research"]["context"]["market"], "all")
