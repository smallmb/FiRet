"""Copilot 提示词结构与跨源新闻去重单元测试。"""

from datetime import datetime, timedelta, timezone

from app.modules.chart_copilot import build_request
from app.modules.news.dedupe import is_same_story, normalize_story_title, story_fingerprint


def test_copilot_prompt_structure_and_trailing_slash_symbol():
    body = {
        "page": {"path": "/symbols/SSE-601939", "title": "建设银行 — FiReT", "content": "ignored"},
        "messages": [{"id": "m1", "role": "user", "parts": [{"type": "text", "text": "分析近期走势"}]}],
    }
    req = build_request(body)
    assert req["research"]["context"]["symbol"] == "SSE:601939"
    inst = req["instructions"]
    assert "## 角色与核心原则" in inst
    assert "<ui_context>" in inst and "</ui_context>" in inst
    assert "当前北京时间：" in inst
    assert "15 分钟发布延迟" in inst


def test_news_dedupe_cross_source_and_numeric_anchors():
    t0 = datetime(2026, 12, 30, 10, 0, tzinfo=timezone.utc)
    t1 = t0 + timedelta(hours=3)
    t_far = t0 + timedelta(days=3)

    a = "财联社12月30日电｜中国央行今日开展3000亿元7天期逆回购操作"
    b = "格隆汇12月30日｜央行开展3000亿元7天期逆回购操作"
    assert normalize_story_title(a) == normalize_story_title(b)
    assert story_fingerprint(a) == story_fingerprint(b)
    assert is_same_story(a, t0, b, t1) is True
    assert is_same_story(a, t0, b, t_far) is False

    # 数字不同的同类快讯不得误判为重复。
    c = "财联社12月30日电｜中国央行今日开展5000亿元7天期逆回购操作"
    assert is_same_story(a, t0, c, t1) is False

    # 过短泛化标题不生成指纹，避免误合并。
    assert story_fingerprint("公告") is None
