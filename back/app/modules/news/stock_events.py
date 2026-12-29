"""证券级事件提取、方向统计及同证券历史检索。"""
import re
from collections import Counter
from datetime import timedelta
from math import log, sqrt

# 仅对有明确措辞的事件赋方向，行情涨跌不参与打分。
RULES = [
    ("经营订单", "中性", r"完成交付|履行完毕|开始供货|通过验收|开始交付"),
    ("股东交易", "负面", r"减持|抛售"), ("股东交易", "正面", r"增持"),
    ("股份回购", "正面", r"回购股份|回购公司|回购了|回购\d|股份回购"),
    ("经营订单", "正面", r"中标|获批上市|签订.{0,8}合同|获得.{0,5}订单"),
    ("经营订单", "负面", r"合同终止|取消订单|丢失订单|暂停中标资格"),
    ("经营业绩", "正面", r"扭亏|预增|(?:净利润|营收|营业收入|销量).{0,18}?(?:增长|上升|大增)"),
    ("经营业绩", "负面", r"亏损扩大|业绩亏损|净利润亏损|预亏|预减|转亏|(?:净利润|营收|营业收入|销量).{0,18}?(?:下降|下滑|减少)"),
    ("监管诉讼", "负面", r"被立案|被罚|处罚决定|被起诉|遭调查"),
    ("分红派息", "中性", r"分红|派息|每10股派"),
    ("业务动态", "中性", r"发布新品|正式发布|达成合作|签署|投产|成立子公司|采购(?:框架|上限)|回购进展"),
    ("融资交易", "中性", r"融资买入|融资偿还|融资余额"),
    ("资本运作", "中性", r"发行债券|配售|收购|并购|定增|增资"),
]
UNCERTAIN = re.compile(r"传闻|据传|或将|辟谣|网传|否认|不实|并未|未能|未曾|没有|不会|取消回购|暂停|终止回购|计划|拟|有望|[？?]")
NEGATED = re.compile(r"(?:未|无意|不再|并非|停止|终止|取消|暂无).{0,24}(?:增持|减持|回购|中标|增长|收购|签订|签署|合作|供货|供应)")


def classify_clause(evidence, alias):
    """先核验事件事实和主体，再使用方向词。"""
    hits = [(kind, label) for kind, label, pattern in RULES if re.search(pattern, evidence)]
    if re.search(r"未与|暂无.{0,6}合作|澄清.{0,8}传闻|不实传闻", evidence):
        return "业务动态", "待核实"
    if "暂停中标资格" in evidence:
        return "经营订单", "负面"
    if "预中标" in evidence and not re.search(r"(?<!预)中标", evidence):
        return "经营订单", "待核实"
    if re.search(r"中标(?:了|由)?(?:[（(]?[0-9.万亿元]+[）)]?)?"+re.escape(alias), evidence):
        if alias not in evidence.split("中标", 1)[0]:
            return "业务动态", "中性"
    # 存在具名标志时，规避把新闻后半段其他公司的监管事件算到当前公司。
    if re.search(r"回购进展\s+\S{2,18}(?:被立案|被罚)", evidence):
        return "业务动态", "中性"
    if re.search(r"(?:实控人|实际控制人).{0,25}被立案", evidence):
        return "监管诉讼", "负面"
    if re.search(r"签署.{0,18}(?:配套供应|供货)协议", evidence) and not UNCERTAIN.search(evidence):
        return "经营订单", "正面"
    if not hits:
        return None
    labels = {label for _, label in hits}
    label = hits[0][1] if len(labels) == 1 else "分歧"
    if UNCERTAIN.search(evidence) or NEGATED.search(evidence):
        label = "待核实"
    return hits[0][0], label


def extract(row, name):
    """按目标公司所在分句定位证据，优先保留标题的明确表述。"""
    alias = re.sub(r"-(?:W|SW|S|B)$", "", name)
    if len(alias) < 2:
        return None
    for field in ("title", "summary"):
        for match in re.finditer(r"[^。！？?；;\n]+[？?]?", (row[field] or "")[:3000]):
            sentence = match.group()
            if alias not in sentence:
                continue
            # 缩小多证券并列报道的判断范围。
            clauses = list(re.finditer(r"[^，,]+", sentence))
            for i, clause in enumerate(clauses):
                if alias not in clause.group():
                    continue
                evidence = clause.group()
                # 后一句只补充承接本公司的角色、收单或供货描述，不拼入其他公司另起的事件。
                context = evidence
                if i + 1 < len(clauses) and re.match(
                    r"(?:其|公司|本公司)?(?:新老)?(?:实控人|实际控制人)|"
                    r"(?:于[0-9年月日./-]{4,16})?(?:收到|取得|获签|向.{0,16}客户)",
                    clauses[i+1].group().lstrip()
                ):
                    context = sentence[clause.start():clauses[i+1].end()]
                contextual = len(context) <= 320 and re.search(
                    r"(?:实控人|实际控制人).{0,20}被立案|(?:收到|取得|获签).{0,24}订单|"
                    r"签署.{0,15}合同.{0,30}向.{0,16}客户", context
                )
                if i + 1 < len(clauses) and re.match(
                    r"(?:公司|其|拟|预计|同比|净利润|营收|销量|中标|获批|回购|被罚|实控人|实际控制人)",
                    clauses[i+1].group().lstrip()
                ):
                    evidence = sentence[clause.start():clauses[i+1].end()]
                judgment = classify_clause(evidence, alias)
                if judgment is None and NEGATED.search(sentence):
                    evidence, judgment = sentence, ("业务动态", "待核实")
                if judgment is None and contextual:
                    judgment = ("监管诉讼" if "被立案" in context else "经营订单", "待核实")
                if judgment is None:
                    continue
                kind, label = judgment
                if re.search(r"传闻|据传|网传|辟谣|[？?]", sentence):
                    label = "待核实"
                if contextual and len(context) > len(evidence):
                    evidence = context
                return dict(id=str(row["article_id"]), title=row["title"], source=row["source_name"],
                            url=row["canonical_url"], published=row["published_at"], field=field,
                            offset=match.start()+sentence.index(evidence), evidence=evidence, kind=kind,
                            label=label, reports=1)
    return None


def grams(value):
    """用相邻字符对兼容中文和数字。"""
    value = re.sub(r"\W+", "", value.lower())
    return {value[i:i+2] for i in range(len(value)-1)}


def anchors(text):
    """提取不可在转载合并中丢失的项目阶段和数字。"""
    return re.findall(r"\d+(?:\.\d+)?|预中标|中标|签署|签订|终止|完成交付|开始供货|履行完毕|通过验收|开始交付", text)


def collect(rows, name):
    """按发布顺序聚合两日内高度重叠的证据，保留首次报道。"""
    events = []
    for row in reversed(rows):
        item = extract(row, name)
        if not item:
            continue
        tokens = grams(item["evidence"])
        duplicate = False
        for old in reversed(events):
            if item["published"] - old["published"] > timedelta(days=2):
                break
            if (old["kind"], old["label"]) != (item["kind"], item["label"]):
                continue
            # 合同进展或不同金额不是重复报道，即使大部分原文重合也分别保留。
            if anchors(old["evidence"]) != anchors(item["evidence"]):
                continue
            other = grams(old["evidence"])
            if (len(tokens & other) >= .78 * max(len(tokens), len(other))
                    or (min(len(tokens), len(other)) >= 12 and (tokens <= other or other <= tokens))):
                old["reports"] += 1
                duplicate = True
                break
        if not duplicate:
            events.append(item)
    return events[::-1]


def distribution(events):
    """方向净值只统计明确分类的事件，无样本时保留空值。"""
    counts = Counter(e["label"] for e in events)
    valid = sum(counts[k] for k in ("正面", "负面", "中性"))
    return dict(total=len(events), valid=valid, counts=counts,
                score=round(100*(counts["正面"]-counts["负面"])/valid, 1) if valid else None)


def similar(target, events, name):
    """仅用更早同类事件构建逆文档频率，剔除公司名及同日重复报道。"""
    pool = [e for e in events if e["kind"] == target["kind"]
            and e["published"] <= target["published"] - timedelta(days=1)]
    alias = name.split("-")[0]
    docs = [grams(e["evidence"].replace(alias, "")) for e in [target, *pool]]
    freq = Counter(token for doc in docs for token in doc)
    weights = {k: (1 + log((1+len(docs))/(1+n)))**2 for k, n in freq.items()}

    def norm(doc):
        return sum(weights[k] for k in doc)

    ranked = []
    for event, doc in zip(pool, docs[1:]):
        common = docs[0] & doc
        if len(common) < 2 or event["title"] == target["title"] or doc == docs[0]:
            continue
        score = norm(common) / sqrt(norm(doc)*norm(docs[0]))
        if score >= .12:
            ranked.append(dict(event, similarity=round(100*score, 1)))
    return sorted(ranked, key=lambda e: -e["similarity"])[:3]
