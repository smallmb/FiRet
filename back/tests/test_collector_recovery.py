"""回归验证单源采集、订阅节流与公告证券边界。"""
from datetime import datetime
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from app.adapters.akshare import intraday, market
from app.adapters.akshare.index_spot import parse_index_spot
from app.adapters.eastmoney_research import filings
from app.modules.quotes import intraday as collector
from app.modules.quotes.trading_calendar import SHANGHAI


class CollectorRecoveryTests(IsolatedAsyncioTestCase):
    async def test_timeout_does_not_switch_sources(self):
        """主源失败时禁止转发到其他行情接口。"""
        for region, provider in (("CN", "Eastmoney"), ("HKEX", "Sina")):
            with patch.object(market, "request", side_effect=TimeoutError()) as request:
                with self.assertRaises(TimeoutError):
                    await market.fetch_indices(region)
                request.assert_awaited_once()
                self.assertEqual(request.await_args.args[1]["provider"], provider)

    async def test_index_ticker_and_clock(self):
        """深市同号股票不能写成上证指数。"""
        fields = [""] * 38
        fields[1:4] = ["上证指数", "000001", "3200"]
        fields[30:33] = ["20261214133000", "12", "0.38"]
        fields[36:38] = ["46", "12"]
        body = "~".join(fields)
        rows = parse_index_spot(f'v_sh000001="{body}";v_sz000001="{body}";')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["as_of"], "2026-12-14T13:30:00+08:00")
        self.assertEqual(rows[0]["turnover"], 120000)

    async def test_stale_minute_rejected(self):
        """过期行情与空结果均不切换数据源。"""
        old = {"provider": "Sina", "records": [{"time": "2026-12-11T10:00:00", "close": 5, "low": 4, "high": 6}]}
        with patch.object(intraday, "request", return_value=old) as source:
            with self.assertRaises(RuntimeError):
                await intraday.fetch_intraday("stock", "SSE:603993", target_date="2026-12-14")
            source.assert_awaited_once()

    async def test_hk_primary_only(self):
        with patch.object(intraday, "request", side_effect=RuntimeError("不可用")) as source:
            with self.assertRaises(RuntimeError):
                await intraday.fetch_intraday("stock", "HKEX:01810")
            source.assert_awaited_once()
            self.assertEqual(source.await_args.args[1]["provider"], "Eastmoney")
            with self.assertRaises(ValueError):
                await intraday.fetch_intraday("index", "CSI:930050")
            source.assert_awaited_once()

    async def test_new_watch_throttles_per_symbol(self):
        now = datetime(2026, 12, 14, 10, tzinfo=SHANGHAI)
        with patch.object(collector, "shanghai_now", return_value=now), \
             patch.object(collector, "_stock_attempts", {}), \
             patch.object(collector, "delayed_stock_window", return_value=True), \
             patch.object(collector, "watched_symbols", side_effect=[["HKEX:01810"], ["HKEX:01810", "SSE:603993"]]), \
             patch.object(collector, "sync_intraday_data") as run:
            await collector.sync_watched_stocks()
            await collector.sync_watched_stocks()
            self.assertEqual([c.kwargs["symbols"] for c in run.await_args_list], [["HKEX:01810"], ["SSE:603993"]])

    async def test_filings_filter(self):
        row = {"codes": [{"stock_code": "603993"}], "art_code": "AN123",
               "notice_date": "2026-12-10", "title": "公司公告"}
        with patch("app.adapters.eastmoney_research._get", return_value={
            "success": 1, "data": {"list": [row, dict(row, art_code="AN124", codes=[]), dict(row, art_code="../")]},
        }):
            docs = filings("SSE:603993")
        self.assertEqual(len(docs), 1)
        self.assertTrue(docs[0]["url"].endswith("/603993/AN123.html"))
