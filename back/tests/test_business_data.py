"""Offline, deterministic tests for source normalization and indicator computations."""
import unittest
import pandas as pd
from app.jobs.business_sync import as_date,decimal,currency_code
from app.jobs.news_sync import parse_feed,normalize_url,clear_markup
from app.services.technical_service import aggregate,calculate

class BusinessNormalizationTests(unittest.TestCase):
    def test_chinese_numeric_units(self):
        self.assertEqual(str(decimal("1.25亿")),"125000000.00")
        self.assertEqual(str(decimal("3.5%")),"3.5")
        self.assertIsNone(decimal(False))
        self.assertIsNone(decimal("—"))
    def test_dates_currency(self):
        self.assertEqual(str(as_date("20260930")),"2026-09-30")
        self.assertEqual(str(as_date("2026-09-30T00:00:00")),"2026-09-30")
        self.assertEqual(currency_code("人民币","HK"),"CNY")
    def test_rss_normalize(self):
        feed=(b'<?xml version="1.0"?><rss><channel><item>'
              b'<title>Bank quarterly results</title>'
              b'<link>https://example.org/article?utm_source=test&amp;id=1</link>'
              b'<pubDate>Thu, 05 Nov 2026 07:00:00 GMT</pubDate>'
              b'<description><![CDATA[<p>Net income rose.</p>]]></description>'
              b'</item></channel></rss>')
        articles=parse_feed(feed)
        self.assertEqual(len(articles),1)
        self.assertEqual(articles[0]["canonical_url"],"https://example.org/article?id=1")
        self.assertEqual(articles[0]["summary"],"Net income rose.")
        self.assertEqual(articles[0]["published_at"].year,2026)
        self.assertIsNone(normalize_url("javascript:alert(1)"))

class TechnicalTests(unittest.TestCase):
    def test_reproducible_indicators_and_periods(self):
        index=pd.date_range("2025-01-01",periods=270,freq="B")
        close=[100+i*0.1+(i%10)*0.03 for i in range(len(index))]
        df=pd.DataFrame({"open":close,"high":[c+1 for c in close],"low":[c-1 for c in close],
            "close":close,"volume":[1000]*len(index)},index=index)
        values=calculate(df)
        self.assertTrue(any(name=="SMA200" for name,_,_,_ in values))
        self.assertTrue(any(name=="MACD_HIST" for name,_,_,_ in values))
        self.assertTrue(all(signal in (-1,0,1) for _,_,_,signal in values))
        self.assertLess(len(aggregate(df,"1M")),len(df))
        self.assertLess(len(aggregate(df,"1Y")),len(aggregate(df,"1M")))
if __name__=="__main__":unittest.main()
