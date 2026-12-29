import unittest
from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo
from app.modules.quotes.intraday import due_primary_indices,primary_index_symbols
from app.adapters.akshare.intraday import normalize_minutes

class PrimaryIndexCollectionTests(unittest.TestCase):
    def test_primary_indices_do_not_require_subscription(self):
        self.assertIn("SZSE:399001",primary_index_symbols())
        self.assertIn("HKEX:HSI",primary_index_symbols())
    def test_price_only_no_invented_ohlc(self):
        result=normalize_minutes([{"time":"2026-11-25T14:59:00","close":123.4,"volume":None,"amount":None}],"SSE","TencentTimeline")
        self.assertEqual(len(result),1)
        for key in ("open","high","low","volume","turnover"):
            self.assertIsNone(result[0][key])
    def test_closed_mainland_missing_is_due_while_hk_open(self):
        now=datetime(2026,11,25,15,36,tzinfo=ZoneInfo("Asia/Shanghai"))
        with patch("app.modules.quotes.intraday_repository.get_intraday_bars",return_value=[]):
            due=due_primary_indices(now)
        self.assertIn("SZSE:399001",due)
        self.assertIn("HKEX:HSI",due)
