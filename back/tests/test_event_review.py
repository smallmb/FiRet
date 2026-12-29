"""验证逐条事件核验、主体归属和原文定位，不调用外部服务。"""
from unittest import TestCase
from unittest.mock import Mock

from app.modules.news.event_review import review_evidence
from app.modules.news.stock_events import extract


def review(text, label="中性", **fields):
    """用固定的模型返回模拟可能出错的主体、事实和引文。"""
    api = Mock(reader="测试模型")
    raw = dict(actor="甲公司", role="目标公司", status="已确认", evidence=text,
               event_type="order", direction=1, reason="取得订单。")
    api.extract_event.return_value = {**raw, **fields}
    return review_evidence("甲公司", dict(evidence=text, label=label), api)


def candidate(text):
    """保持原始文章定位字段，便于核对分句。"""
    row = dict(title=text, article_id=1, summary=None, source_name="公告",
               canonical_url="", published_at="2026-01-01")
    return extract(row, "甲公司")


class EventReviewTest(TestCase):
    def test_actor_and_offset(self):
        text = "公告。甲公司：全资子公司乙厂完成验收，于2026年1月2日收到客户订单，丙公司被罚。"
        event = candidate(text)
        quote = "甲公司：全资子公司乙厂完成验收，于2026年1月2日收到客户订单"
        self.assertEqual((event["offset"], event["evidence"], event["published"]), (3, quote, "2026-01-01"))
        self.assertEqual(event["label"], "待核实")
        result = review(quote, event["label"], actor="乙厂", role="子公司")
        self.assertEqual(result["assessment"], "正面")

    def test_unrelated_company(self):
        self.assertIsNone(candidate("甲公司参加会议，乙公司实控人被立案"))
        self.assertIsNone(candidate("甲公司参加会议，乙公司收到客户订单"))
        for text in ("甲公司与乙公司合作，乙公司收到订单", "甲公司向乙公司采购，供应商获得订单"):
            self.assertEqual(review(text)["assessment"], "中性")
        text = "甲公司子公司丙厂参会，乙厂收到订单"
        self.assertEqual(review(text, actor="乙厂", role="子公司")["assessment"], "中性")
        self.assertEqual(review("甲公司收到客户订单", role="交易对手")["assessment"], "中性")

    def test_regulatory_roles(self):
        fields = dict(event_type="regulatory_penalty", direction=-1)
        result = review("甲公司：股东张三被罚", "负面", actor="张三", role="普通股东", **fields)
        self.assertEqual(result["assessment"], "中性")
        event = candidate("甲公司今日停牌，新老实控人被立案")
        result = review(event["evidence"], event["label"], actor="新老实控人", role="实控人", **fields)
        self.assertEqual(result["assessment"], "负面")
        result = review("甲公司参会，乙公司实控人被立案", actor="实控人", role="实控人", **fields)
        self.assertEqual(result["assessment"], "中性")

    def test_uncertainty_and_cancellation(self):
        for text in ("甲公司预中标项目", "甲公司否认收到订单", "甲公司拟签署供货合同"):
            self.assertEqual(review(text, "正面")["assessment"], "待核实")
        self.assertEqual(review("甲公司收到订单后客户取消订单", "负面")["assessment"], "负面")
        self.assertEqual(review("甲公司收到客户订单", status="传闻")["assessment"], "中性")
        self.assertEqual(review("甲公司签署采购合同")["assessment"], "中性")

    def test_bad_output_preserves_rules(self):
        for fields in (dict(evidence="甲公司虚构订单"), dict(actor="乙公司"), dict(direction=4), dict(reason="")):
            result = review("甲公司收到客户订单", **fields)
            self.assertEqual(result["assessment"], "中性")
            self.assertIn("warning", result)
            self.assertNotIn("interpretation", result)
