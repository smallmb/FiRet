"""验证交易时间来自报价记录，并区分两种来源的成交单位。"""

import unittest

from app.integrations.akshare.timestamped_quotes import parse_sina_quotes, parse_tencent_quotes


class TimestampedQuoteTests(unittest.TestCase):
    def test_star_market_volume_is_already_shares(self):
        # 腾讯科创板和普通沪深股票使用不同成交量单位，新浪股数可交叉验证。
        fields = [""] * 38
        for index, value in {1:"寒武纪",3:"42.07",4:"41",5:"41",6:"357126181",
                             30:"20261111161447",31:"1.07",32:"2.61",33:"43",34:"40",37:"1475318"}.items():
            fields[index] = value
        rows = parse_tencent_quotes('v_sh688825="' + "~".join(fields) + '";')
        self.assertEqual(rows[0]['volume'],357126181)

    def test_tencent_price_and_time_are_from_same_record(self):
        # 明确列出交易时间、价格和成交单位，防止用采集时间替代交易时间。
        fields = [""] * 38
        for index, value in {
            1: "比亚迪", 3: "82.15", 4: "84.44", 5: "84.10", 6: "12",
            30: "20261111143751", 31: "-2.29", 32: "-2.71",
            33: "84.20", 34: "82.00", 37: "98.7",
        }.items():
            fields[index] = value
        rows = parse_tencent_quotes('v_sz002594="' + "~".join(fields) + '";')
        self.assertEqual(rows[0]["as_of"], "2026-11-11T14:37:51+08:00")
        self.assertEqual(rows[0]["price"], 82.15)
        self.assertEqual(rows[0]["volume"], 1200)
        self.assertEqual(rows[0]["turnover"], 987000)
        fields[30] = ""
        self.assertEqual(parse_tencent_quotes('v_sz002594="' + "~".join(fields) + '";'), [])

    def test_sina_fallback_uses_its_own_date_and_price(self):
        # 备用来源必须整条替换，不能把时间拼到另一来源的价格上。
        fields = ["0"] * 32
        fields[0:10] = ["比亚迪", "84.10", "84.44", "82.13", "84.20", "82.00", "82.12", "82.13", "1200", "987000"]
        fields[30:32] = ["2026-11-11", "14:37:54"]
        row = parse_sina_quotes('var hq_str_sz002594="' + ",".join(fields) + '";')[0]
        self.assertEqual(row["as_of"], "2026-11-11T14:37:54+08:00")
        self.assertEqual(row["price"], 82.13)
        self.assertEqual(row["volume"], 1200)
        self.assertEqual(row["turnover"], 987000)
