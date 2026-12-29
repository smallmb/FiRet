"""验证全量日线回填的日期边界、成交量单位和异常行情拦截。"""

import unittest
from unittest.mock import patch

from scripts.backfill_stock_daily import collect_history
from market_data import _stock_currency
import pandas as pd


class StockBackfillTests(unittest.TestCase):
    """使用固定来源数据验证回填规则，不访问外部行情服务。"""

    def test_stock_counter_currency(self):
        """人民币和美元柜台独立计价，不能按港元或汇率换算后的价格保存。"""
        for exchange, code, expected in (("SSE", "600036", "CNY"), ("HKEX", "00700", "HKD"),
                                         ("HKEX", "08551", "HKD"), ("HKEX", "80700", "CNY"),
                                         ("HKEX", "09001", "USD"), ("HKEX", "09618", "HKD"),
                                         ("HKEX", "09888", "HKD"), ("HKEX", "09400", "USD")):
            with self.subTest(code=code):
                self.assertEqual(_stock_currency(exchange, code), expected)

    def test_a_volume_and_date_filter(self):
        """腾讯适配器已换算的普通 A 股股数保留原值，超出日期区间的数据不能入库。"""
        frame = pd.DataFrame([
            {"date": day, "open": 10, "close": 11, "high": 12, "low": 9, "volume": 20, "amount": 21000}
            for day in ("2026-11-03", "2026-11-04", "2026-11-05")
        ])
        with patch("akshare.stock_zh_a_hist_tx", return_value=frame):
            result = collect_history(("SSE:600000", "2026-11-04", "2026-11-04"))
        self.assertEqual(result["status"], "success")
        self.assertEqual(len(result["bars"]), 1)
        self.assertEqual(result["bars"][0]["volume"], 20)
        self.assertEqual(result["bars"][0]["turnover"], 21000)

    def test_hk_volume_is_already_shares(self):
        """港股源成交量已经是股数，不能再次乘一百。"""
        frame = pd.DataFrame([{"date": "2026-11-04", "open": 10, "close": 11, "high": 12, "low": 9, "volume": 20}])
        with patch("akshare.stock_hk_hist", return_value=frame):
            result = collect_history(("HKEX:00700", "2026-11-04", "2026-11-04"))
        self.assertEqual(result["bars"][0]["volume"], 20)

    def test_source_anomaly_is_recorded_without_inventing_prices(self):
        """保留来源中的异常价格并登记告警，不能伪造最高价或丢弃整段历史。"""
        frame = pd.DataFrame([{"date": "2026-11-04", "open": 10, "close": 15, "high": 12, "low": 9, "volume": 20}])
        with patch("akshare.stock_hk_hist", return_value=frame):
            result = collect_history(("HKEX:00700", "2026-11-04", "2026-11-04"))
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["bars"][0]["high"], 12)
        self.assertEqual(len(result["ohlc_warnings"]), 1)

    def test_negative_volume_is_rejected(self):
        """拒绝负成交量，避免无效数值覆盖数据库中的真实行情。"""
        frame = pd.DataFrame([{"date": "2026-11-04", "open": 10, "close": 11, "high": 12, "low": 9, "volume": -20}])
        with patch("akshare.stock_hk_hist", return_value=frame):
            result = collect_history(("HKEX:00700", "2026-11-04", "2026-11-04"))
        self.assertEqual(result["error"], "NegativeValue")
        self.assertNotIn("bars", result)

    def test_tencent_shenzhen_000_volume(self):
        """本机腾讯适配器漏转深市 000 股票的成交量，回填时须补转为股。"""
        frame = pd.DataFrame([{"date": "2026-11-04", "open": 10, "close": 11, "high": 12, "low": 9, "volume": 20, "amount": 21000}])
        with patch("akshare.stock_zh_a_hist_tx", return_value=frame):
            result = collect_history(("SZSE:000001", "2026-11-04", "2026-11-04"))
        self.assertEqual(result["bars"][0]["volume"], 2000)

    def test_hk_temporary_code_no_secondary_source(self):
        """临时代码在东财缺失时记录失败，不能发出其他请求。"""
        with patch("akshare.stock_hk_hist", side_effect=ValueError) as primary, \
             patch("akshare.stock_hk_daily") as secondary, patch("requests.get") as direct:
            result = collect_history(("HKEX:02955", "2026-11-04", "2026-11-04"))
        self.assertEqual(result["status"], "failed")
        primary.assert_called_once()
        secondary.assert_not_called()
        direct.assert_not_called()


if __name__ == "__main__":
    unittest.main()
