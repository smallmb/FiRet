"""覆盖批量错序、漏项、跨证券串条与快照边界。"""
from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from app.modules.news.batch_review import classify, eligible
from app.modules.news.review_store import location, read, save
from app.modules.news.stock_sentiment import project_history


class BatchTest(TestCase):
    def setUp(self):
        self.row = dict(id="1", label="正面", title="甲公司中标重大项目", evidence="甲公司中标重大项目")
        self.fact = dict(actor="甲公司", role="目标公司", status="已确认", evidence=self.row["title"],
                         event_type="order", direction=1, reason="中标", strength="一般",
                         horizon="中期", relevance="直接")
        self.api = Mock(reader="测试")

    def test_gaps(self):
        # 无效引文不得污染结果，补发时保留原始编号。
        valid = dict(index=1, events=[self.fact])
        bad = dict(index=0, events=[dict(self.fact, evidence="甲公司虚假证据")])
        self.api.extract_event.side_effect = [
            dict(items=[valid, bad, dict(valid, index=9)]),
            dict(items=[dict(valid, index=0), dict(valid, events=[dict(self.fact, direction=-1)])])]
        result, calls = classify("甲公司", [self.row, self.row], self.api)
        self.assertEqual((len(result), calls), (2, 2))
        self.assertEqual(result[1][0]["interpretation"], "正面")
        self.assertNotIn('"index": 1', self.api.extract_event.call_args.args[0])

    def test_multi(self):
        row = dict(self.row, evidence="甲公司中标重大项目，甲公司预中标另一项目")
        other = dict(self.fact, status="预案", evidence="甲公司预中标另一项目")
        self.api.extract_event.return_value = dict(items=[dict(index=0, events=[self.fact, other])])
        results, calls = classify("甲公司", [row], self.api)
        self.assertEqual(calls, 1)
        self.assertEqual([f["interpretation"] for f in results[0]], ["正面", "待核实"])

    def test_filter_and_budget(self):
        self.assertTrue(eligible(self.row))
        self.assertFalse(eligible(dict(self.row, title="Top 10 公司排名")))
        self.api.extract_event.return_value = dict(items=[])
        self.assertEqual(classify("甲公司", [self.row], self.api, 1), ({}, 1))

    def test_partial_stage_not_saved(self):
        # 即使引用正确，也不能把只识别已中标的结果当成完整分析。
        row = dict(self.row, evidence="甲公司中标及预中标项目")
        fact = dict(self.fact, evidence=row["evidence"])
        self.api.extract_event.return_value = dict(items=[dict(index=0, events=[fact])])
        self.assertEqual(classify("甲公司", [row], self.api), ({}, 2))

    def test_snapshot(self):
        # 早于处理时间的历史页面不能读取未来结果。
        with TemporaryDirectory() as folder, patch("app.modules.news.review_store.ROOT", Path(folder)):
            stock = SimpleNamespace(symbol="S", name="甲公司")
            config = SimpleNamespace(model="模型", base_url="服务")
            path = location(stock, self.row, config)
            save(path, [self.fact])
            now = datetime.now(timezone.utc)
            self.assertIsNone(read(path, now-timedelta(days=1)))
            self.assertEqual(read(path, now)["facts"], [self.fact])
            self.assertNotEqual(path, location(stock, dict(self.row, evidence="更正"), config))
            config.model = "其他"
            self.assertNotEqual(path, location(stock, self.row, config))

    def test_progress(self):
        target = dict(self.row, evidence="甲公司项目编号：ABC-123", published=2, url="")
        rows = [dict(target, published=3), dict(target, published=1, id="2"),
                dict(target, published=1, evidence="甲公司合同编号：ABC-123")]
        self.assertEqual([e["id"] for e in project_history(target, rows)], ["2"])
