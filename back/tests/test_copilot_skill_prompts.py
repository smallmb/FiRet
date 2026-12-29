"""验证技能元数据、指令注入和新闻样本范围。"""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

from app.modules.chart_copilot import build_request
from app.modules.copilot_research.catalog import AGENTS, load_skills
from app.modules.copilot_research.data import news_events
from app.modules.copilot_skills import list_skills


class SkillPromptTests(TestCase):
    def test_skill_metadata_and_injection(self):
        skills = load_skills()
        public = {skill["id"]: skill for skill in list_skills()}
        self.assertEqual(skills.keys(), public.keys())
        for name, skill in skills.items():
            self.assertIn(skill["agent"], AGENTS)
            self.assertTrue(skill["default_prompt"])
            self.assertNotIn("followups", skill)
            self.assertEqual(public[name]["default_prompt"], skill["default_prompt"])
            self.assertNotIn("instructions", public[name])

        request = build_request({
            "page": {"path": "/symbols/SZSE-000338/", "title": "潍柴动力"},
            "skill_id": "news-sentiment",
            "messages": [{"role": "user", "parts": [{"type": "text", "text": "分析新闻情绪"}]}],
        })
        workflow = skills["news-sentiment"]["instructions"]
        self.assertEqual(request["instructions"].count(workflow), 1)
        self.assertNotIn(skills["news-sentiment"]["default_prompt"], request["instructions"])

    def test_news_events_report_truncation(self):
        session = MagicMock()
        session.__enter__.return_value = session
        session.execute.return_value.mappings.return_value.all.return_value = list(range(201))
        event = dict(id="1", title="标题", source="来源", url="链接", published="时间",
                     evidence="证据", kind="业务动态", label="中性", reports=1)
        with patch("app.modules.copilot_research.data.get_session_factory", return_value=lambda: session), \
             patch("app.modules.copilot_research.data.instrument",
                   return_value=SimpleNamespace(instrument_id=1, name="目标")), \
             patch("app.modules.copilot_research.data.collect", return_value=[event] * 12) as collect:
            result = news_events("SZSE:000338")
        self.assertEqual(len(collect.call_args.args[0]), 200)
        self.assertTrue(result["sample"]["article_limit_reached"])
        self.assertEqual(result["sample"]["matched_events"], 12)
        self.assertEqual(len(result["events"]), 10)
