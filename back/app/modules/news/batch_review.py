"""按证券批量核验。上游文件与修改说明见开发计划及同目录许可。"""
import json
import re
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from .event_record import EventRecord
from .event_review import _PROMPT, verify_record

# 改编自 PokieTicker_A 的 layer0.py，公告只有标题时用已定位的证据代替摘要。
LIST_PATTERN = re.compile(
    r"^\d+\s+(最|十大|最佳|最差|最大|最多|最高|最低|best|top|worst)\b",
    re.IGNORECASE,
)
LIST_PATTERN_2 = re.compile(
    r"\b(top|best|worst|十大|排名)\s*\d+\b", re.IGNORECASE
)


def eligible(event):
    """只筛选额外的模型任务，不改变原始新闻与规则窗口。"""
    t = event["title"].strip()
    desc = event["evidence"].strip()
    if not t or not desc or LIST_PATTERN.search(t) or LIST_PATTERN_2.search(t):
        return False
    return len(desc) >= 8 or event["label"] in ("正面", "负面")


class Fact(EventRecord):
    """影响强度和期限仅为模型估计，不计入规则净值。"""
    strength: Literal["弱", "一般", "较强", "重大", "不明确"]
    horizon: Literal["短期", "中期", "长期", "不明确"]
    relevance: Literal["直接", "间接", "不明确"]


class Judgment(BaseModel):
    index: int = Field(strict=True, ge=0)
    events: list[Fact] = Field(min_length=1, max_length=3)


class Batch(BaseModel):
    items: list[Judgment]


_INSTRUCTIONS = _PROMPT.replace("提取当前报道中与目标公司最直接的一件事实。",
    "逐条按原编号index返回items。每条提取一至三件独立事实放在events，中标和预中标须分开。"
    "不得合并不同编号的证据。影响强度、期限、相关程度无依据填不明确。")


def classify(name, raw_items, adapter, max_calls=2):
    """改编自 FinRobot news_classifier.py。使用同步 SDK，逐项验引，最多补一次。"""
    judgments = {}
    calls = 0
    for _attempt in range(min(max_calls, 2)):
        missing = [i for i in range(len(raw_items)) if i not in judgments]
        if not missing:
            break
        inputs = [{"index": i, "原文": raw_items[i]["evidence"][:320]} for i in missing]
        prompt = _INSTRUCTIONS + json.dumps({"目标": name, "新闻": inputs}, ensure_ascii=False)
        calls += 1
        # 鉴权和限流等服务错误直接向上抛出，不立即重试。
        raw = adapter.extract_event(prompt, Batch.model_json_schema())
        items = raw.get("items") if isinstance(raw, dict) else None
        if not isinstance(items, list):
            continue
        for item in items:
            try:
                result = Judgment.model_validate(item)
            except ValidationError:
                continue
            idx = result.index
            if idx not in missing or idx in judgments:
                continue
            # 明确并列的两个阶段若只返回一个状态，归入漏项，禁止保存不完整判断。
            text = raw_items[idx]["evidence"][:320]
            if re.search(r"(?<!预)中标(?:及|和|、|与)预中标", text):
                if not {"已确认", "预案"} <= {event.status for event in result.events}:
                    continue
            facts = []
            for event in result.events:
                review = verify_record(name, raw_items[idx], event, adapter.reader)
                if review.get("warning"):
                    break
                facts.append(dict(review, strength=event.strength, horizon=event.horizon,
                                  relevance=event.relevance))
            else:
                judgments.setdefault(idx, facts)
    return judgments, calls
