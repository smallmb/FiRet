"""使用同篇新闻和历史披露构造一级公司关系及影响路径。"""
import re
from datetime import timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import aliased

from app.modules.instruments.instrument_model import InstrumentDimension as I
from .models import NewsArticle as A, NewsInstrumentRelation as R
from .stock_sentiment import linked_articles

UNCERTAIN = re.compile(r"传闻|辟谣|网传|未[曾有与能向为]|否认|尚未|暂未|暂无|未签|终止|解除|取消|不再|无直接|拟签|拟向|预中标")
SUPPLY = r"(?:供应|供货|提供|交付|销售)"
PURCHASE = r"(?:采购|购买|订购)"


def role_in(left, right, quote):
    """只在同一分句同时出现双方时判断；方向取决于明确的采购或供应动词。"""
    a, b = map(re.escape, (left, right))
    invalid = UNCERTAIN.search(quote) or re.search(r"[？?]", quote)
    if invalid or not (left in quote and right in quote):
        return None
    # 间距限制避免把后半句第三家公司的供应动作归给前面的两方。
    roles = set()
    for supplier, buyer, role in ((a, b, "客户"), (b, a, "供应商")):
        sells = supplier+r"[^、，；。]{0,22}(?:向|为)"+buyer+r"[^、，；。]{0,15}"+SUPPLY
        buys = buyer+r"[^、，；。]{0,22}向"+supplier+r"[^、，；。]{0,15}"+PURCHASE
        if re.search(sells, quote) or re.search(buys, quote):
            roles.add(role)
        # 合同分句省略供货方时，须有前文签约双方和回指“其”才能确认方向。
        if re.search(supplier+r"[^、；。]{0,15}与"+buyer
                     +r"[^、；。]{0,15}(?:签署|签订)[^；。]{1,36}(?:为其提供|向其供应|向其供货)", quote):
            roles.add(role)
    if len(roles) == 1:
        return roles.pop()
    if len(roles) > 1:
        return "同文提及"
    # 只有两个公司名之间存在连接词时，才把签约描述作为合作证据。
    partner = r"[^、，；。]{0,18}[与和同]%s[^、，；。]{0,28}(?:签署|签订|达成合作|联合中标|联合开发)"
    if re.search(a+(partner % b), quote) or re.search(b+(partner % a), quote):
        return "合作方"
    return "同文提及"


def connection(row, company, peer):
    """保留最长可核查的同句证据。标题与摘要相互冲突时保留较弱的关系。"""
    quotes = []
    for field in ("title", "summary"):
        # 问号必须保留，避免把提问误当成事实陈述。
        for found in re.finditer(r"[^。；！？\n]+[！？]?", (row[field] or "")[:3500]):
            quote = found.group().strip()
            if company in quote and peer in quote and len(quote) <= 260:
                quotes.append(quote)
    if not quotes:
        return None
    rejected = next((q for q in quotes if UNCERTAIN.search(q)), None)
    if rejected:
        return "待核实", rejected
    found = [(role_in(company, peer, q), q) for q in quotes]
    roles = {r for r, _ in found} & {"供应商", "客户"}
    if len(roles) == 1:
        return next(item for item in found if item[0] in roles)
    if len(roles) > 1:
        return "待核实", found[0][1]
    partner = next((item for item in found if item[0] == "合作方"), None)
    if partner:
        return partner
    return found[0][0] or "待核实", found[0][1]


def _article_peers(session, stock, rows, cutoff):
    """只取已关联且已知道的上市公司，同名多地上市优先展示同市场代码。"""
    stmt = (select(R.article_id, I.name, I.symbol, I.market)
            .join(I, I.instrument_id == R.instrument_id)
            .where(R.article_id.in_([r["article_id"] for r in rows]), R.created_at <= cutoff,
                   I.instrument_type == "stock", I.name != stock.name))
    lookup = {}
    for article_id, name, symbol, market in session.execute(stmt):
        if len(name) < 2:
            continue
        by_name = lookup.setdefault(article_id, {})
        rank = (market != stock.market, symbol)
        if name not in by_name or rank < by_name[name]:
            by_name[name] = rank
    return lookup


def impact_path(role, company, peer, target, current):
    """只对业务相关、方向明确的供需关系给出条件推演，保留历史关系的时效限制。"""
    if (role not in {"供应商", "客户"} or target["kind"] not in {"经营订单", "经营业绩", "业务动态"}
            or target["label"] not in {"正面", "负面", "中性"} or UNCERTAIN.search(target["evidence"])):
        return None
    prefix = "" if current else "若历史合作仍在持续，"
    if role == "供应商":
        return prefix + f"若{company}调整采购规模，{peer}的订单量可能随之变化。需核对采购公告。"
    return prefix + f"若{company}调整供货计划，{peer}的交付进度可能受到影响。需核对履约披露。"


def connections(session, stock, target, cutoff):
    """历史边只用事件发生前发表、截止时可见的报道；当前报道优先。"""
    ids = linked_articles(stock.instrument_id, cutoff)
    direct = session.execute(ids.where(A.article_id == int(target["id"]))).mappings().all()
    other_relation = aliased(R)
    multi_stock = (select(other_relation.article_id).join(I, I.instrument_id == other_relation.instrument_id)
                   .where(other_relation.article_id == A.article_id, other_relation.created_at <= cutoff,
                          I.instrument_type == "stock", I.name != stock.name).correlate(A).exists())
    historical = session.execute(ids.where(
        A.published_at >= target["published"]-timedelta(days=730), A.published_at < target["published"],
        multi_stock, or_(A.title.op("~")("采购|供应|供货|交付|合作|销售|签署|签订"),
                         A.summary.op("~")("采购|供应|供货|交付|合作|销售|签署|签订"))
    ).order_by(A.published_at.desc(), A.article_id.desc()).limit(240)).mappings().all()
    evidence = {}
    for row in [*direct, *historical]:
        evidence[row["article_id"]] = row
    peers = _article_peers(session, stock, evidence.values(), cutoff)
    current, prior = {}, {}
    for row in evidence.values():
        is_current = str(row["article_id"]) == target["id"]
        for name, (_, symbol) in peers.get(row["article_id"], {}).items():
            relationship = connection(row, stock.name, name)
            if not relationship:
                continue
            role, quote = relationship
            if not is_current and role == "待核实" and UNCERTAIN.search(quote):
                # 更新的否认等信息会截断同一公司的更早历史关系。
                prior.setdefault(name, None)
            if not is_current and role not in {"供应商", "客户", "合作方"}:
                continue
            impact = impact_path(role, stock.name, name, target, is_current)
            (current if is_current else prior).setdefault(name, dict(
                name=name, symbol=symbol, role=role, evidence=quote, impact=impact,
                supplier=name if role == "供应商" else stock.name if role == "客户" else None,
                customer=name if role == "客户" else stock.name if role == "供应商" else None,
                article_id=str(row["article_id"]), title=row["title"], source=row["source_name"],
                url=row["canonical_url"], published=row["published_at"]))
    historical_edges = [edge for name, edge in prior.items() if name not in current and edge is not None]
    return dict(current=list(current.values())[:8], historical=historical_edges[:8])
