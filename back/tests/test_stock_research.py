"""验证机构去重、证券隔离、时间边界和来源异常处理。"""

from datetime import date
from unittest import TestCase
from unittest.mock import patch

from app.adapters import eastmoney_research as source
from app.modules.fundamentals.research import eps_estimates, research, _slot


class ResearchTests(TestCase):
    def setUp(self):
        _slot.cache_clear()
        self.addCleanup(_slot.cache_clear)

    @patch.object(source, "_get")
    def test_employee_security_and_count(self, get):
        get.return_value = {"success": True, "result": {"data": [
            {"SECUCODE": "600036.SZ", "EMP_NUM": 98},
            {"SECUCODE": "600036.SH", "EMP_NUM": 100},
        ]}}
        self.assertEqual(source.employees("SSE:600036"), 100)
        self.assertIsNone(source.employees("SZSE:000001"))
        get.return_value["result"]["data"][1]["EMP_NUM"] = -5
        self.assertIsNone(source.employees("SSE:600036"))

    @patch.object(source, "_get")
    def test_report_window_and_duplicate(self, get):
        def report(day, org, label, code="600036"):
            return {"publishDate": day, "orgName": org, "emRatingName": label, "predictThisYearEps": int(day[-2:]), "stockCode": code}
        get.return_value = {"data": [
            report("2026-11-01", "甲", "增持"),
            report("2026-11-02", "甲", "买入"),
            report("2026-11-03", "甲", "未评级"),
            report("2026-11-01", "乙", "中性"),
            report("2026-11-04", "丙", "买入"),
            report("2026-10-31", "丁", "买入"),
            report("2026-11-02", "戊", "卖出", "000001"),
        ]}
        rows = source.reports("SSE:600036", date(2026,11,1), date(2026,11,3))
        self.assertTrue(all("rating" not in row and "title" not in row for row in rows))
        self.assertEqual(eps_estimates(rows), [
            {"year": "2026", "count": 2, "mean": 2, "low": 1, "high": 3}
        ])

    @patch("app.adapters.stock_analysis.monthly_ratings")
    @patch.object(source, "reports")
    def test_ratings_never_use_commentary(self, reports, monthly):
        """内地、香港都只使用月度表，空表及请求失败不得合成评级。"""
        monthly.return_value = "https://example.org", []
        for code in ("SSE:601288", "SZSE:300750", "HKEX:00700"):
            payload = research(code, "analyst-ratings")
            self.assertEqual((payload["status"], payload["method"]), ("empty", "monthly"))
            self.assertNotIn("items", payload)
        monthly.side_effect = TimeoutError
        self.assertEqual(research("SSE:600036", "analyst-ratings")["status"], "unavailable")
        reports.assert_not_called()

    @patch.object(source, "reports", return_value=[])
    @patch.object(source, "employees", side_effect=TimeoutError)
    def test_source_status_and_cache(self, employees, reports):
        for _ in range(2):
            self.assertEqual(research("SSE:600036", "employees")["status"], "unavailable")
            self.assertEqual(research("SSE:600036", "eps-estimates")["status"], "empty")
        self.assertEqual(research("BSE:920001", "employee-history")["status"], "unsupported")
        employees.assert_called_once()
        reports.assert_called_once()
