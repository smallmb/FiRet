from unittest import TestCase

from app.modules.market_analysis.statistics import rankings
from app.modules.quotes.published_market import intraday_range, market_movers


class PublishedMarketTests(TestCase):
    def test_all_exchanges_and_stable_ranking(self):
        rows = [
            dict(symbol="SSE:600001", market="SSE", change_percent=2, volume=10, turnover=30, high=12, low=10),
            dict(symbol="BSE:920001", market="BSE", change_percent=5, volume=20, turnover=20, high=15, low=10),
            dict(symbol="SZSE:000001", market="SZSE", change_percent=2, volume=10, turnover=10, high=None, low=0),
        ]
        ranks = market_movers(rows, 3)
        self.assertEqual([row["symbol"] for row in ranks["gainers"]], ["BSE:920001", "SSE:600001", "SZSE:000001"])
        self.assertEqual(ranks["volume"][0]["symbol"], "BSE:920001")
        self.assertEqual(ranks["active"][0]["symbol"], "SSE:600001")
        self.assertEqual(ranks["volatile"][0]["volatility"], 0.5)
        self.assertIsNone(intraday_range(rows[2]))
        overview = rankings({"quotes": rows}, 3, ("gainers", "volume", "active", "volatile"))
        for key in overview:
            self.assertEqual([row["symbol"] for row in overview[key]], [row["symbol"] for row in ranks[key]])
