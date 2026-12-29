import unittest, tempfile, os
from pathlib import Path
from unittest.mock import patch
from datetime import datetime,timezone,date
import httpx
from app.integrations.fuyao import credentials
from app.integrations.fuyao.client import get,thscode,ProviderError
from app.collectors.fuyao.normalize import bars,groups,news

class FuyaoTests(unittest.TestCase):
    def test_fixed_host_and_header(self):
        def handler(r):
            self.assertEqual(r.url.host,"fuyao.aicubes.cn")
            self.assertEqual(r.headers["x-api-key"],"fixture-key")
            self.assertEqual(r.url.path,"/api/meta/tickers/search")
            self.assertNotIn("fixture-key",str(r.url))
            return httpx.Response(200,json={"code":0,"data":{"item":[]}})
        self.assertEqual(get("fixture-key","test",{"q":"600519"},transport=httpx.MockTransport(handler)),{"item":[]})
    def test_business_error_and_redirect(self):
        for response in (httpx.Response(200,json={"code":2004,"message":"fixture-key","data":None}),httpx.Response(302,headers={"location":"https://example.org/"})):
            with self.assertRaises(ProviderError) as cm:get("fixture-key","test",{},transport=httpx.MockTransport(lambda r:response))
            self.assertNotIn("fixture-key",str(cm.exception))
    def test_symbol_mapping(self):
        self.assertEqual(thscode("SSE:600519"),"600519.SH")
        self.assertEqual(thscode("SZSE:000001"),"000001.SZ")
        with self.assertRaises(ValueError):thscode("HKEX:00700")
    def test_bar_no_missing_volume_or_future(self):
        t=int(datetime(2025,1,2,tzinfo=timezone.utc).timestamp()*1000)
        row={"date_ms":t,"open_price":10,"high_price":12,"low_price":9,"close_price":11,"volume":100,"turnover":1000}
        self.assertEqual(len(bars([row,dict(row,volume=None)],date(2025,1,1),date(2025,1,3))),1)
        self.assertFalse(bars([dict(row,volume=None)],date(2025,1,1),date(2025,1,3)))
    def test_group_partial(self):
        self.assertEqual(list(groups({"item":[{"thscode":"600519.SH"},{"thscode":"000001.SZ"}]},["600519.SH"])),["600519.SH"])
    def test_news_exact_ticker_and_timestamp(self):
        t=int(datetime(2025,1,2,tzinfo=timezone.utc).timestamp()*1000)
        rows,links=news({"items":[{"title":"News","summary":"Summary","jump_url":"https://example.org/a","publish_time_ms":t}]},"SSE:600519")
        self.assertEqual(len(rows),1);self.assertEqual(next(iter(links.values()))[0][0],"SSE:600519")
    @unittest.skipUnless(os.name=="nt","Windows DPAPI")
    def test_dpapi_roundtrip_no_plaintext(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(credentials,"PATH",Path(folder)/"test.dpapi"):
            credentials.save_key("fixture-key")
            self.assertNotIn(b"fixture-key",credentials.PATH.read_bytes())
            self.assertEqual(credentials.read_key(),"fixture-key")
            credentials.clear_key();self.assertIsNone(credentials.read_key())
