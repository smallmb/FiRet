"""验证分钟数据清洗、真实会话时间与不补造数据的边界。"""

from datetime import datetime, timezone
import unittest
from unittest.mock import patch

from app.integrations.akshare.intraday import normalize_minutes
from market_data import _intraday_payload


class IntradayNormalizationTests(unittest.TestCase):
    """来源时间、缺失开盘价和成交量单位必须保持明确。"""

    def row(self, moment="2026-11-04 09:31:00", **overrides):
        """构造明确标注为测试用途的来源记录。"""
        return {"时间": moment, "开盘": 10, "最高": 11, "最低": 9, "收盘": 10.5, "成交量": 2, **overrides}

    def test_local_time_and_units(self):
        """东财内地的手转换为股，上海时间带明确的时区。"""
        bar = normalize_minutes([self.row()], "SSE", "Eastmoney")[0]
        self.assertEqual(bar["time"], "2026-11-04T09:31:00+08:00")
        self.assertEqual(bar["volume"], 200)
        self.assertEqual(datetime.fromisoformat(bar["time"]).astimezone(timezone.utc).hour, 1)

    def test_missing_open_is_not_fabricated(self):
        """来源开盘为零时保留空值，收盘分时仍可使用。"""
        bar = normalize_minutes([self.row(**{"开盘": 0})], "HKEX", "Eastmoney")[0]
        self.assertIsNone(bar["open"])
        self.assertEqual(bar["volume"], 2)

    def test_lunch_and_invalid_prices_are_removed(self):
        """午休、非有限价格和超出高低范围的记录都不进入图表。"""
        records = [self.row("2026-11-04 12:00:00"), self.row(**{"收盘": float("nan")}), self.row(**{"收盘": 12})]
        self.assertEqual(normalize_minutes(records, "SSE", "Sina"), [])

    def test_duplicate_minutes_keep_latest_record_and_sort(self):
        """同一分钟去重并按实际时间排序。"""
        records = [self.row("2026-11-04 09:32:00"), self.row(), self.row(**{"收盘": 10.8})]
        bars = normalize_minutes(records, "SSE", "Sina")
        self.assertEqual(len(bars), 2)
        self.assertEqual(bars[0]["close"], 10.8)
        self.assertLess(bars[0]["time"], bars[1]["time"])

    def test_hong_kong_keeps_noon_minutes(self):
        """港股上午交易至十二点，不能套用内地十一点半收盘。"""
        self.assertEqual(len(normalize_minutes([self.row("2026-11-04 11:59:00")], "HKEX", "Eastmoney")), 1)


class IntradayApiTests(unittest.TestCase):
    """API 缺数据时不得将演示曲线伪装成分钟行情。"""

    def setUp(self):
        """固定在已知交易日的盘中，测试不依赖执行当天。"""
        # 固定在延迟发布窗口之后，14:03 分钟线此时已可对外展示。
        clock = patch("app.repositories.intraday_repository.shanghai_now", return_value=datetime.fromisoformat("2026-11-04T14:19:00+08:00"))
        clock.start()
        self.addCleanup(clock.stop)

    def test_hong_kong_index_reports_unavailable(self):
        """没有文档支持的港股指数返回明确的缺失状态。"""
        result = _intraday_payload("index", "HKEX:UNVERIFIED")
        self.assertEqual(result["data_mode"], "unavailable")
        self.assertEqual(result["data"]["bars"], [])

    @patch("app.repositories.intraday_repository.previous_close", return_value=10)
    @patch("app.repositories.intraday_repository.get_intraday_bars")
    def test_real_session_and_future_whitespace(self, read_bars, _baseline):
        """仅扩展未来横轴，午休不补点，缺失开盘价禁用 OHLC。"""
        read_bars.return_value = [{"time": "2026-11-04T14:03:00+08:00", "as_of": "2026-11-04T14:03:00+08:00", "open": None, "high": 11, "low": 10, "close": 10.5, "fetched_at": datetime.now(timezone.utc), "provider": "AKShare · 测试", "source_api": "test"}]
        result = _intraday_payload("stock", "SSE:600036")
        self.assertEqual(result["data"]["session_date"], "2026-11-04")
        self.assertEqual(result["data"]["interval"], "1m")
        self.assertFalse(result["data"]["ohlc_available"])
        self.assertEqual(result["data"]["whitespace"][0]["time"], "2026-11-04T13:00:00+08:00")
        self.assertTrue(all(set(point) == {"time"} for point in result["data"]["whitespace"]))


if __name__ == "__main__":
    unittest.main()
