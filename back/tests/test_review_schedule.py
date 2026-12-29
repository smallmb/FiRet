"""测试自动计划的预算、停用、项目归属和条件影响，不访问远程模型。"""
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.entrypoints.workers import news_review as worker
from app.modules.news import review_schedule as schedule
from app.modules.news.event_connections import impact_path
from app.modules.news.stock_sentiment import project_history, project_stage


class ReviewScheduleTest(TestCase):
    def test_budget(self):
        with (
            TemporaryDirectory() as root,
            patch.object(schedule, "PLAN", Path(root)/"plan.json") as plan,
            patch.object(schedule, "USAGE", Path(root)/"used.json"),
            patch.object(worker, "collector_lock", return_value=nullcontext(True)),
            patch.object(worker, "load_config", return_value=SimpleNamespace(configured=True)),
            patch.object(worker, "NewsAPI"),
            patch.object(worker, "candidates", return_value=(SimpleNamespace(name="甲公司"), [(None, {})])),
            patch.object(worker, "classify", return_value=({}, 1)) as classify,
        ):
            worker.tick()
            classify.assert_not_called()
            schedule.persist(plan, schedule.Schedule(enabled=True, symbols=["SSE:600284"], daily=1))
            worker.tick()
            worker.tick()
            classify.assert_called_once()
            self.assertEqual(schedule.usage().calls, 1)

    def test_timeline(self):
        target = dict(evidence="甲公司完成交付《城东快速路建设工程》", published=3)
        earlier = dict(evidence="甲公司中标《城东快速路建设工程》", published=1, id=1, title="甲", url="")
        history = project_history(target, [earlier, dict(earlier, published=4),
                                           dict(earlier, evidence="甲公司中标《城西快速路建设工程》")])
        self.assertEqual([item["stage"] for item in history], ["中标"])
        self.assertEqual(project_stage(target["evidence"]), "履约完成")
        self.assertEqual(project_stage("拟终止合同"), "未确认")

    def test_conditions(self):
        target = dict(kind="经营订单", label="正面", evidence="甲公司中标项目")
        self.assertIn("历史合作", impact_path("客户", "甲", "乙", target, False))
        self.assertIsNone(impact_path("同文提及", "甲", "乙", target, True))
        self.assertIsNone(impact_path("客户", "甲", "乙", dict(target, evidence="否认中标"), True))
