"""计算带拒答的情绪分类指标，保留每例预测和真实标签进行复核。"""
from collections import Counter
from datetime import timedelta
import re

from .stock_events import grams

LABELS = ("正面", "中性", "负面", "待核实")


def same_report(left, right):
    """结合标题、数字和时间识别转载，保留同期数字不同的财报。"""
    if left["url"] and left["url"] == right["url"]:
        return True
    title, other = left["title"], right["title"]
    if re.sub(r"\W+", "", title) == re.sub(r"\W+", "", other):
        return True
    if left["symbol"] != right["symbol"] or abs(left["published"]-right["published"]) > timedelta(days=3):
        return False
    if re.findall(r"\d+(?:\.\d+)?", title) != re.findall(r"\d+(?:\.\d+)?", other):
        return False
    a, b = grams(title), grams(other)
    return len(a & b) >= max(10, .78*max(len(a), len(b)))


def deduplicate_cases(entries):
    """同一事件只计首次报道；显式归组和自动转载识别都发生在切分之前。"""
    accepted, earlier = [], []
    seen_groups, seen_ids = set(), set()
    for case in sorted(entries, key=lambda item:(item["published"], item["article_id"], item["symbol"])):
        duplicate = (case["event_group"] in seen_groups or case["article_id"] in seen_ids
                     or any(same_report(case, known) for known in earlier))
        seen_groups.add(case["event_group"])
        seen_ids.add(case["article_id"])
        earlier.append(case)
        if not duplicate:
            accepted.append(case)
    return accepted


def score(expected, predicted):
    """同时报告宏平均 F1、覆盖率及覆盖样本准确率。"""
    matrix = {label: Counter() for label in LABELS}
    for actual, prediction in zip(expected, predicted, strict=True):
        matrix[actual][prediction] += 1
    hits = sum(matrix[label][label] for label in LABELS)
    covered = len(predicted)-predicted.count("待核实")
    scores = {}
    for label in LABELS:
        correct = matrix[label][label]
        support = expected.count(label)
        assigned = predicted.count(label)
        scores[label] = dict(support=support, precision=correct/assigned if assigned else None,
                             recall=correct/support if support else None,
                             f1=2*correct/(support+assigned) if support+assigned else None)
    f1s = [stats["f1"] for stats in scores.values() if stats["support"]]

    def ratio(numerator, denominator):
        return round(numerator/denominator, 4) if denominator else None

    return dict(count=len(expected), accuracy=ratio(hits, len(expected)),
                macro_f1=ratio(sum(f1s), len(f1s)), coverage=ratio(covered, len(expected)),
                covered_accuracy=ratio(hits-matrix["待核实"]["待核实"], covered),
                by_label=scores, confusion=matrix)
