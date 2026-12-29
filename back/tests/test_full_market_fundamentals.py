"""Offline checks for normalized detailed financials and full-market classification."""
import unittest
from app.models.financial_metadata import SPECS,A_EXTRA_METRICS,HK_EXTRA_METRICS,unit_for_metric
from scripts.full_market_fundamentals import relevant,satisfied

class SourceSchemas(unittest.TestCase):
    def test_source_mappings_registered(self):
        self.assertEqual(unit_for_metric(A_EXTRA_METRICS["常用指标","毛利率"]),"percent")
        self.assertEqual(unit_for_metric(HK_EXTRA_METRICS["CURRENT_RATIO"]),"ratio")
        self.assertEqual(unit_for_metric(HK_EXTRA_METRICS["BPS"]),"currency_per_share")
        self.assertEqual(unit_for_metric("eps_basic"),"currency_per_share")
    def test_no_unsupported_securities(self):
        self.assertEqual(relevant({"symbol":"BSE:920000","name":"安徽凤凰","security_kind":"unknown"}),"BSE")
        self.assertIsNone(relevant({"symbol":"HKEX:07552","name":"两倍看空","security_kind":"leveraged"}))
        self.assertIsNone(relevant({"symbol":"HKEX:02800","name":"盈富基金","security_kind":"unknown"}))
    def test_satisfied_uses_detailed_metrics_not_any_report(self):
        row={"instrument_id":1}
        found={"balance":{1},"valuation_cn":{1},"valuation_hk":set()}
        detailed={"cn":{1:7},"hk":{},"hk_period":{}}
        self.assertFalse(satisfied(row,"financial_metrics","CN",found,detailed))
        self.assertTrue(satisfied(row,"balance_metrics","CN",found,detailed))
        self.assertFalse(satisfied(row,"valuation_rows","HK",found,detailed))

if __name__=="__main__":unittest.main()
