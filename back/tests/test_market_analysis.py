import unittest
from datetime import date, datetime, timezone
from app.collectors.macro.indicators import normalize
from app.collectors.index.constituents import parse_members
from app.services.market_statistics import rankings

class AnalysisTests(unittest.TestCase):
    def test_macro_period_and_null(self):
        rows=[{"月份":"2026年10月份","全国-同比增长":"0.7"},{"月份":"2026年10月份","全国-同比增长":None}]
        values=list(normalize("macro_china_cpi",rows))
        self.assertEqual(len(values),1)
        self.assertEqual(values[0][1],date(2026,10,31))
    def test_macro_filters_unemployment_subgroups(self):
        rows=[{"date":"202610","item":"全国城镇调查失业率 ","value":"5.1"},{"date":"202610","item":"其他失业率","value":"9"}]
        self.assertEqual(len(list(normalize("macro_china_urban_unemployment",rows))),1)
    def test_constituents_validate_prefix_dedupe_and_dates(self):
        now=datetime(2026,11,24,tzinfo=timezone.utc)
        rows=[{"symbol":"sz000001","code":"000001"},{"symbol":"sh000001","code":"000001"},{"symbol":"sz000001","code":"000001"}]
        result=parse_members("SZSE:399001","index_stock_cons_sina",rows,now.date(),now)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["symbol"],"SZSE:000001")
    def test_rank_no_missing_ratios_or_wrong_sign(self):
        data={"quotes":[{"symbol":"A","change_percent":-2,"relative_volume":None},{"symbol":"B","change_percent":1,"relative_volume":3}]}
        r=rankings(data,10)
        self.assertEqual([q["symbol"] for q in r["unusual"]],["B"])
        self.assertEqual([q["symbol"] for q in r["gainers"]],["B"])
        self.assertEqual([q["symbol"] for q in r["losers"]],["A"])
