import unittest
from datetime import date
from app.collectors.news.archive import announcement_articles,stock_articles

class NewsArchiveTests(unittest.TestCase):
    def test_only_requested_notice_day_and_date_precision(self):
        row={"公告标题":"Notice","公告日期":"2026-11-23T00:00:00","网址":"https://example.org/a","公告类型":"Report"}
        result=announcement_articles([row,dict(row,公告日期="2026-11-22")],date(2026,11,23))
        self.assertEqual(len(result),1)
        self.assertIn("无具体发布时间",result[0]["summary"])
        self.assertEqual(result[0]["published_at"].isoformat(),"2026-11-22T16:00:00+00:00")
    def test_stock_news_original_link_and_time(self):
        row={"新闻标题":"News","新闻内容":"summary","新闻链接":"https://example.org/b","发布时间":"2026-11-23 19:55:00"}
        self.assertEqual(len(stock_articles([row,dict(row,新闻链接=None)])),1)

    def test_notice_code_only_accepts_provider_path(self):
        from app.collectors.news.archive import notice_code,notice_links
        url="https://data.eastmoney.com/notices/detail/300144/AN202611241831997080.html"
        self.assertEqual(notice_code(url),"300144")
        self.assertIsNone(notice_code(url.replace("data.eastmoney.com","example.org")))
        self.assertEqual(notice_links([{"canonical_url":url,"dedupe_key":"key"}],{"300144":["SZSE:300144"]})["key"][0][0],"SZSE:300144")
        self.assertFalse(notice_links([{"canonical_url":url,"dedupe_key":"key"}],{"300144":["SZSE:300144","SSE:300144"]}))
    def test_stock_search_requires_evidence(self):
        from app.collectors.news.archive import stock_links
        rows=[{"title":"Market", "summary":"腾讯控股（00700.HK）", "dedupe_key":"ok"},
              {"title":"Market", "summary":"成交额00700万元", "dedupe_key":"bad"}]
        self.assertEqual(set(stock_links(rows,"HKEX:00700","腾讯控股")),{"ok"})
        self.assertFalse(stock_links(rows,"HKEX:00001","长和"))
