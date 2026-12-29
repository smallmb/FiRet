"""覆盖新闻去重、事件归属、同股历史排序和收盘边界。"""
from datetime import datetime, timedelta
from unittest import TestCase

from app.modules.news.stock_events import collect, distribution, extract, similar
from app.modules.quotes.event_returns import reaction_dates
from app.modules.quotes.trading_calendar import SHANGHAI, _calendar


class StockEventsTest(TestCase):
    now = datetime(2025, 3, 7, 15, tzinfo=SHANGHAI)

    def article(self, title, days=0):
        # 模拟按时间降序读取的新闻行。
        return dict(title=title, article_id=days, published_at=self.now-timedelta(days=days),
                    summary=None, source_name="测试", canonical_url="")

    def test_duplicates_and_history(self):
        title = "甲公司中标电网储能项目一期"
        rows = [self.article(title), self.article(title, 1),
                self.article("甲公司中标电网储能项目二期", 8)]
        events = collect(rows, "甲公司")
        self.assertEqual([e["reports"] for e in events], [2, 1])
        self.assertEqual(similar(events[0], events, "甲公司")[0]["id"], "8")
        self.assertFalse(similar(events[1], events, "甲公司"))

    def test_scope_and_evidence(self):
        # 同一公司作为项目业主和中标方时，方向与可比样本不同。
        self.assertEqual(extract(self.article("乙公司中标甲公司旗下矿山工程"), "甲公司")["label"], "中性")
        self.assertEqual(extract(self.article("乙公司联合甲公司中标矿山工程"), "甲公司")["label"], "正面")
        row = self.article("乙公司中标，甲公司被罚")
        event = extract(row, "甲公司")
        self.assertEqual(event["label"], "负面")
        self.assertEqual(row["title"][event["offset"]:], event["evidence"])
        self.assertIsNone(extract(row, "丙公司"))
        self.assertEqual(distribution([event])["score"], -100)

    def test_event_status_and_subject(self):
        examples = [
            ("甲公司：2026年前三季度，公司营业收入同比增长15%", "正面"),
            ("甲公司、乙公司披露回购进展 丙集团被立案", "中性"),
            ("甲公司盘中下跌，实际控制人涉嫌违规被立案", "负面"),
            ("乙公司：未与甲公司签署任何合作协议", "待核实"),
            ("甲公司：预中标市政服务项目", "待核实"),
        ]
        for title, label in examples:
            with self.subTest(title=title):
                self.assertEqual(extract(self.article(title), "甲公司")["label"], label)

    def test_unknown_is_not_neutral(self):
        for title in ["甲公司未中标", "网传甲公司回购股份", "甲公司增持？"]:
            event = extract(self.article(title), "甲公司")
            self.assertEqual(event["label"], "待核实")
            self.assertIsNone(distribution([event])["score"])
        self.assertIsNone(distribution([])["score"])

    def test_close_boundary(self):
        # 周五收盘后计入周一，港股同一时刻仍处于交易时段。
        self.assertEqual([d.day for d in reaction_dates(_calendar("CN"), self.now)], [7, 10, 12, 14])
        self.assertEqual(reaction_dates(_calendar("HKEX"), self.now)[1].day, 7)
