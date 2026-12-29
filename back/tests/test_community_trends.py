"""检查公开名单解析，不从原站卡片误用报价或其他组件的证券。"""

import unittest

from app.jobs.community_trends import parse_community_trends


class CommunityTrendsTests(unittest.TestCase):
    def test_extracts_only_matching_market_and_normalizes_hk_code(self):
        # 只保留指定组件里的股票，报价字段不进入名单表。
        html = """
        <a href="/symbols/SSE-600000/">其他组件股票</a>
        <div data-an-widget-id="trend-symbols">
          <div data-qa-id="ticker-card">
            <a href="/symbols/HKEX-700/"><span class="subTitle-ZX0qbvAP">腾讯控股</span></a>
            <img src="https://s3-symbol-logo.tradingview.com/tencent.svg">
            <span class="js-symbol-last">99999</span>
          </div>
          <div data-qa-id="ticker-card">
            <a href="/symbols/SSE-600519/"><span class="subTitle-ZX0qbvAP">贵州茅台</span></a>
          </div>
        </div>"""
        hk = parse_community_trends(html, "HKEX")
        self.assertEqual([item["symbol"] for item in hk], ["HKEX:00700"])
        self.assertEqual(hk[0]["name"], "腾讯控股")
        self.assertNotIn("price", hk[0])
        self.assertEqual([item["symbol"] for item in parse_community_trends(html, "CN")], ["SSE:600519"])

    def test_missing_component_is_failure(self):
        # 来源异常不能被误当作空排名覆盖最近一次成功名单。
        with self.assertRaises(ValueError):
            parse_community_trends("<html>暂不可用</html>", "CN")
