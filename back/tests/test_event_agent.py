"""用可控的语义向量检查时间边界、原文引用和分歧处理。"""
from datetime import datetime, timedelta, timezone
from unittest import TestCase

import numpy as np

from app.modules.news.event_agent import analyze_event


class ApiStub:
    encoder = "测试向量模型"
    reader = "测试模型"

    @staticmethod
    def encode(texts):
        # 第一组正面原型与事件一致，其他原型正交。
        return np.array([[1., 0.]] * (len(texts) - 6) + [[0., 1.]] * 6)

    @staticmethod
    def extract_event(prompt, schema):
        return dict(actor="甲公司", role="目标公司", evidence="甲公司中标", direction=-1,
                    status="已确认", event_type="major_contract", reason="测试分歧")


class EventAgentTest(TestCase):
    def test_review(self):
        # 排除未来和转载，交叉核验不同模型方向。
        now = datetime.now(timezone.utc)
        target = dict(id="1", evidence="甲公司中标项目", title="新订单", label="正面",
                      kind="经营订单", published=now)
        old = dict(target, id="2", title="历史项目", evidence="甲公司中标大型工程",
                   published=now-timedelta(days=10))
        future = dict(old, id="3", published=now+timedelta(days=1))
        supplier = dict(old, id="4", evidence="乙公司与甲公司签订供货协议")
        answer = analyze_event("甲公司", target, [old, target, future, supplier], ApiStub)
        self.assertEqual([e["id"] for e in answer["history"]], ["2"])
        self.assertEqual(answer["verdict"], "分歧")
        altered = dict(target, evidence="甲公司取得新的订单", label="待核实")
        answer = analyze_event("甲公司", altered, [], ApiStub)
        self.assertIsNone(answer["reader"])
        self.assertEqual(answer["verdict"], "待核实")

    def test_archive_has_separate_ranked_results(self):
        # 较早年度的事件获得独立的检索配额。
        now = datetime.now(timezone.utc)
        target = dict(id="1", evidence="甲公司中标项目", title="新订单", label="正面",
                      kind="经营订单", published=now)
        old = dict(target, id="2", title="旧订单", evidence="甲公司中标大型工程",
                   published=now-timedelta(days=400))
        period = dict(start=now-timedelta(days=730), end=now-timedelta(days=365),
                      scanned=1, truncated=False, events=[old])
        result = analyze_event("甲公司", target, [target], ApiStub, memory=[period])
        self.assertFalse(result["history"])
        self.assertEqual(result["memory"][0]["matches"][0]["id"], "2")
