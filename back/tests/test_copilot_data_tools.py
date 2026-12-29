"""验证研究上下文和行情时间范围。"""
from datetime import datetime, timedelta
from unittest import TestCase
from unittest.mock import patch

import pandas as pd

from app.modules.chart_copilot import build_request
from app.modules.copilot_research.data import price_data
from app.modules.quotes.trading_calendar import SHANGHAI


class CopilotDataToolsTests(TestCase):
    def test_page_text_and_chart_bars_are_not_model_evidence(self):
        message = {"role": "user", "parts": [{"type": "text", "text": "分析近三个月走势"}]}
        request = build_request({"messages": [message], "page": {
            "path": "/symbols/SZSE-000338/", "title": "潍柴动力", "content": "过期价格 12345"}})
        self.assertNotIn("12345", request["instructions"])
        self.assertEqual(request["research"]["context"], {"symbol": "SZSE:000338", "requested_period": "3mo"})
        self.assertTrue(request["research"]["require_tool"])
        chart = build_request({"messages": [message], "chart": {"symbol": "SZSE:000338", "name": "潍柴动力",
            "timeframe": "1D", "currency": "CNY", "bars": [{"date": "2026-01-01", "open": 12345,
            "high": 12345, "low": 12345, "close": 12345, "volume": 100}]}})
        self.assertNotIn("12345", chart["instructions"])

    def test_five_day_window_is_selected_before_weekly_aggregation(self):
        today = datetime.now(SHANGHAI).date()
        dates = pd.date_range(end=today - timedelta(days=1), periods=40, freq="D")
        frame = pd.DataFrame({"open": 10., "high": 12., "low": 9., "close": 11., "volume": 100.}, index=dates)
        with patch("app.modules.copilot_research.data.price_frame", return_value=(frame, {"adjust": "none"})), \
             patch("app.modules.copilot_research.data.completed_daily_date", return_value=dates[-1].date()):
            daily = price_data("SZSE:000338", period="5d")
            weekly = price_data("SZSE:000338", interval="1W", period="5d")
        self.assertEqual(len(daily["recent"]), 5)
        self.assertEqual(sum(row["volume"] for row in weekly["recent"]), 500.)
        self.assertFalse(daily["stale"])
