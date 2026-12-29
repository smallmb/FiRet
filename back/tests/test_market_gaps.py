"""Unit tests for HK cap unit, dividend parsing and financial normalization."""
import unittest
from decimal import Decimal
from app.jobs.market_gap_sync import HKD_YI,hk_cash_value
from app.jobs.business_sync import decimal,as_date

class MarketGapsTests(unittest.TestCase):
    def test_hk_market_cap_unit(self):
        # Baidu 2026-11-04 Tencent value: 36516.06 units of HKD 100 million.
        self.assertEqual(Decimal("36516.06")*HKD_YI,Decimal("3651606000000.00"))
    def test_hk_cash_dividend_currency(self):
        self.assertEqual(hk_cash_value("每股派港币5.3元"),(Decimal("5.3"),"HKD"))
        self.assertEqual(hk_cash_value("每股派人民币1.5元"),(Decimal("1.5"),"CNY"))
        self.assertEqual(hk_cash_value("以股代息"),(None,None))
    def test_a_share_cash_per_ten(self):
        self.assertEqual(decimal("1.20")/Decimal(10),Decimal("0.12"))
    def test_dates(self):
        self.assertEqual(str(as_date("2026-09-30T00:00:00")), "2026-09-30")
if __name__=="__main__":unittest.main()
