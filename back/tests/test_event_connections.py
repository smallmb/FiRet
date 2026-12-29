"""覆盖供需方向、明确否认和拒答后的评估分母。"""
from unittest import TestCase

from app.modules.news.event_connections import connection
from datetime import datetime, timedelta, timezone

from app.modules.news.sentiment_evaluation import deduplicate_cases, score


class EventConnectionTest(TestCase):
    def test_supply_roles(self):
        row = {"title": "甲公司向乙公司供货", "summary": None}
        self.assertEqual(connection(row, "甲公司", "乙公司")[0], "客户")
        self.assertEqual(connection(row, "乙公司", "甲公司")[0], "供应商")
        row["summary"] = "乙公司否认甲公司供货"
        self.assertEqual(connection(row, "甲公司", "乙公司")[0], "待核实")
        row = {"title": "甲公司：暂未向乙公司供应储能模块", "summary": None}
        self.assertEqual(connection(row, "甲公司", "乙公司")[0], "待核实")
        row = {"title": "甲公司子公司与乙公司签署配套供应协议，为其提供储能模块", "summary": None}
        self.assertEqual(connection(row, "乙公司", "甲公司")[0], "供应商")

    def test_news_event_stays_in_earliest_period(self):
        before = datetime(2026, 12, 7, tzinfo=timezone.utc)
        record = dict(article_id=1, event_group="集团项目", symbol="SSE:600000",
                      published=before, title="甲公司正式取得某市轨道交通项目中标通知", url="https://example.test/a")
        cross_market = dict(record, article_id=2, symbol="HKEX:00123", published=before+timedelta(days=2),
                            title="甲集团公布铁路项目合同", url="https://example.test/b")
        unrelated = dict(cross_market, article_id=3, event_group="另一项目",
                         title="其他项目投资披露", url="https://example.test/c")
        self.assertEqual([x["article_id"] for x in deduplicate_cases([unrelated, cross_market, record])], [1, 3])

    def test_cooperation_in_summary(self):
        row = {"title": "甲公司牵手乙公司如何盈利？", "summary": "甲公司与乙公司签署合作协议。"}
        self.assertEqual(connection(row, "甲公司", "乙公司"), ("合作方", "甲公司与乙公司签署合作协议"))
        row["summary"] = "甲公司股价上涨，乙公司公布季报。"
        self.assertEqual(connection(row, "甲公司", "乙公司")[0], "待核实")

    def test_evaluation_coverage(self):
        metrics = score(["正面", "待核实", "负面"], ["正面", "待核实", "待核实"])
        self.assertEqual(metrics["coverage"], .3333)
        self.assertEqual(metrics["accuracy"], .6667)
        self.assertEqual(metrics["covered_accuracy"], 1)
