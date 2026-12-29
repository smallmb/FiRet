from unittest import TestCase
from datetime import timedelta
from app.collectors.task_queue import refresh_delay
from app.collectors.news.collector import DEFAULT_DISABLED, refresh_minutes, local_feed_url

class CollectorFrequencyTests(TestCase):
    def test_fundamentals_refresh(self):
        self.assertEqual(refresh_delay("dividends"),timedelta(days=1))
        self.assertEqual(refresh_delay("financial_metrics"),timedelta(days=7))
        self.assertEqual(refresh_delay("company_profile"),timedelta(days=30))
    def test_news_cadence(self):
        self.assertEqual(refresh_minutes("cls_telegraph"),3)
        # 港股旧路由已停用；启用的全局来源按现行三分钟策略执行。
        self.assertIn("cls_hk", DEFAULT_DISABLED)
        self.assertEqual(refresh_minutes("gelonghui_live"), 3)
        self.assertEqual(local_feed_url("http://127.0.0.1:1201","/cls/telegraph"),"http://127.0.0.1:1201/cls/telegraph")
