"""DB-backed integration smoke tests; no upstream network and no write operations."""
import unittest
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1]/".env")
from fastapi.testclient import TestClient
from main import app

class GapAPIIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client=TestClient(app)
    def get_json(self,path):
        response=self.client.get(path)
        self.assertEqual(response.status_code,200,(path,response.text[:300]))
        return response.json()
    def test_stock_news_pagination_and_article_scope(self):
        # 每页读取一篇，翻页和详情查询必须保留证券归属。
        path = "/api/v1/stocks/SZSE:002594/news"
        first = self.get_json(path + "?page_size=1")
        second = self.get_json(path + "?page_size=1&page=2")
        self.assertGreaterEqual(first["total"], 2)
        self.assertTrue(first["has_more"])
        self.assertEqual(second["page"], 2)
        self.assertNotEqual(first["items"][0]["id"], second["items"][0]["id"])
        item = first["items"][0]
        article_id = item["id"].removeprefix("rss-")
        self.assertEqual(self.get_json(path + "/" + article_id)["item"], item)
        unrelated = next(code for code in ("SSE:601939", "HKEX:00700", "SSE:600036")
                         if code not in {symbol["code"] for symbol in item["symbols"]})
        response = self.client.get(f"/api/v1/stocks/{unrelated}/news/{article_id}")
        self.assertEqual(response.status_code, 404)

    def test_hk_listing(self):
        result=self.get_json("/api/v1/stocks/HKEX:00700/listing")
        self.assertEqual(result["data_mode"],"stored")
        self.assertEqual(result["listing"]["isin"],"KYG875721634")
        self.assertGreater(result["listing"]["board_lot"],0)
    def test_hk_valuation(self):
        result=self.get_json("/api/v1/stocks/HKEX:00700/valuation-history?limit=25")
        self.assertGreater(result["count"],5)
        for val in result["items"]:
            self.assertEqual(val["currency"],"HKD")
        # Missing cap on individual source dates is legitimate; no fabricated zero-fills.
        self.assertTrue(any(val["market_cap"] is not None for val in result["items"]))
    def test_dividends(self):
        result=self.get_json("/api/v1/stocks/HKEX:00700/dividends")
        self.assertGreater(result["count"],1)
        self.assertTrue(any(e["cash_dividend_per_share"] is not None for e in result["items"]))
    def test_bse_basic(self):
        result=self.get_json("/api/v1/stocks/BSE:920000/fundamentals")
        self.assertEqual(result["market"],"CN")
        self.assertTrue({"total_assets","total_liabilities"}.issubset(
            {x["code"] for x in result["metrics"]}))
    def test_hk_interim(self):
        result=self.get_json("/api/v1/stocks/HKEX:00700/financials?limit=15")
        types={x["report"]["report_type"] for x in result["reports"]}
        self.assertIn("interim_ytd",types)
        self.assertIn("annual",types)
    def test_hk_shareholder_no_fabrication(self):
        result=self.get_json("/api/v1/stocks/HKEX:00700/shareholders")
        self.assertEqual(result["data_mode"],"unavailable")
        self.assertEqual(result["items"],[])
    def test_bse_technical(self):
        result=self.get_json("/api/v1/stocks/BSE:920000/technical-rating?interval=1D")
        self.assertEqual(result["data_mode"],"stored")
    def test_cn_financial_trends_ttm(self):
        result=self.get_json("/api/v1/stocks/SSE:600036/financial-trends?periods=12")
        self.assertGreaterEqual(result["count"],5)
        self.assertTrue(any(x["period"]=="2026-09-30" for x in result["periods"]))
        self.assertIsNotNone(result["ttm"])
        self.assertIn("revenue",result["ttm"]["metrics"])
        self.assertIn("net_profit",result["ttm"]["metrics"])
    def test_hk_trend_does_not_fabricate_calendar_year_ttm(self):
        result=self.get_json("/api/v1/stocks/HKEX:00700/financial-trends")
        self.assertGreaterEqual(result["count"],4)
        self.assertIsNone(result["ttm"])

if __name__=="__main__":unittest.main()
