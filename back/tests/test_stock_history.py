"""验证公开表格的身份校验、财年同比和港股月度评级。"""

from datetime import date
from unittest import TestCase
from unittest.mock import patch

import httpx

from app.adapters import stock_analysis as adapter
from app.modules.fundamentals.research import employee_changes, research, _slot


class HistoryTests(TestCase):
    def setUp(self):
        _slot.cache_clear()
        self.addCleanup(_slot.cache_clear)

    @patch.object(adapter.httpx, "get")
    def test_only_verified_employee_cells(self, get):
        get.return_value = httpx.Response(200, request=httpx.Request("GET", "https://example.org"),
            text="""<title>Example (HKG:0700)</title><main><table>
              <tr><th>Date</th><th>Employees</th></tr>
              <tr><td>Dec 31, 2025</td><td>12,005</td></tr>
              <tr><td>Dec 31, 2024</td><td>Upgrade Pro</td></tr>
              <tr><td>Dec 31, 2023</td><td>0</td></tr></table></main>""")
        url, rows = adapter.employee_history("HKEX:00700")
        self.assertIn("/hkg/0700/", url)
        self.assertEqual(rows, [(date(2025, 12, 31), 12005)])
        with self.assertRaises(ValueError):
            adapter.employee_history("HKEX:09988")

    def test_exact_comparison_dates(self):
        rows = [(date(2026,9,30),200), (date(2026,6,30),120), (date(2025,12,31),100),
                (date(2025,6,30),150), (date(2023,12,31),70)]
        history = employee_changes(rows, date(2026,7,1))
        self.assertEqual(history[0]["change_percent"], -20)
        self.assertEqual(history[0]["change"], -30)
        self.assertIsNone(history[1]["change"])

    @patch.object(adapter, "_tables")
    def test_monthly_coverage(self, tables):
        # 票数缺失、总数不符和未来月份不能出现在汇总中。
        rows = [["Rating", "Apr '24", "May '24", "Jun '24", "Jul '99"]]
        rows += [[key, "1", "1", "1", "1"] for key in adapter.LABELS]
        rows[1][1] = "-"
        rows.append(["Total", "5", "6", "5", "5"])
        tables.return_value = "https://example.org/", [rows]
        payload = research("HKEX:00700", "analyst-ratings")
        self.assertEqual(payload["method"], "monthly")
        self.assertEqual([row["month"] for row in payload["months"]], ["2024-06"])
        self.assertEqual(payload["counts"]["持有"], 1)
        self.assertNotIn("items", payload)
