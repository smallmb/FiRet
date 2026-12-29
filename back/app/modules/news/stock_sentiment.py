"""按请求时间读取真实关联新闻，证券级结果不写入文章级情绪表。"""
from datetime import timedelta
import re

from sqlalchemy import select

from app.adapters.news_model_config import ModelUnavailable, load_config
from .review_store import location, read
from app.modules.quotes.event_returns import event_market
from .models import NewsArticle as A, NewsInstrumentRelation as R, NewsSource as S
from .stock_events import collect, distribution, similar


def linked_articles(instrument_id, cutoff):
    """统一证券关联和新闻可用时间，供事件分析及评估复用。"""
    return (select(A.article_id, A.title, A.summary, A.canonical_url, A.published_at, S.source_name)
            .select_from(R).join(A, A.article_id == R.article_id).join(S, S.source_id == A.source_id)
            .where(R.instrument_id == instrument_id, R.created_at <= cutoff,
                   A.fetched_at <= cutoff, A.published_at <= cutoff))


def read_events(session, stock, cutoff):
    """保留近一年统计口径和事件身份。"""
    stmt = (linked_articles(stock.instrument_id, cutoff)
            .where(A.published_at >= cutoff-timedelta(days=365))
            .order_by(A.published_at.desc(), A.article_id.desc()).limit(1001))
    rows = session.execute(stmt).mappings().all()
    return collect(rows[:1000], stock.name), len(rows)


def read_memory(session, stock, target, cutoff):
    """逐年读取持久新闻档案，防止报道密集期占用旧事件的全部名额。"""
    groups = []
    for year in range(1, 3):
        start = cutoff-timedelta(days=365*(year+1))
        end = cutoff-timedelta(days=365*year)
        stmt = (linked_articles(stock.instrument_id, cutoff)
                .where(A.published_at >= start, A.published_at < end, A.published_at < target["published"])
                .order_by(A.published_at.desc(), A.article_id.desc()).limit(501))
        rows = session.execute(stmt).mappings().all()
        events = collect(rows[:500], stock.name)
        groups.append(dict(start=start, end=end, scanned=min(len(rows), 500),
                           truncated=len(rows)>500, events=events))
    return groups


def project_stage(text):
    """按明确措辞标记阶段，预案与否认优先于已发生动作。"""
    for stage, pattern in (
        ("未确认", r"否认|并未|尚未|传闻|拟终止|拟签"),
        ("终止", r"终止合同|合同终止|解除合同|取消订单"),
        ("履约完成", r"履行完毕|完成交付|通过验收"),
        ("执行中", r"开始交付|开始供货|开工"),
        ("签约", r"签署|签订"),
        ("中标及预中标", r"中标[及和、与]预中标"),
        ("候选", r"预中标|中标候选人"),
        ("中标", r"中标"),
    ):
        if re.search(pattern, text):
            return stage
    return "披露"


def project_key(event):
    """不将无编号的泛称、框架协议和多个项目拼成一条时间线。"""
    text = event["evidence"]
    keys = set(re.findall(r"(项目编号|合同编号|招标编号)\s*[:：]\s*([A-Za-z0-9][A-Za-z0-9_-]{5,})(?![A-Za-z0-9_./-])", text))
    if not keys:
        keys = {("项目名称", name) for name in re.findall(
            r"[《“]([^《》“”\n]{6,72}(?:项目|工程|标段))[》”]", text)}
    return next(iter(keys)) if len(keys) == 1 else None


def project_history(target, events):
    """只串联同股较早的明确项目标识，保留每次披露的链接与时间。"""
    key = project_key(target)
    if not key:
        return []
    return [dict(id=e["id"], published=e["published"], title=e["title"], url=e["url"],
                 stage=project_stage(e["evidence"]), match=key[0], project=key[1])
            for e in events if e["published"] < target["published"] and project_key(e) == key][:6]


def analyze(session, stock, cutoff):
    """一次获取两个统计窗口与历史样本，并显式标记截断。"""
    events, count = read_events(session, stock, cutoff)
    windows = []
    for n in (0, 1):
        end = cutoff - timedelta(days=n)
        start = end - timedelta(days=1)
        windows.append(distribution([e for e in events if start < e["published"] <= end]))
    selected = events[:10]
    try:
        config = load_config()
    except ModelUnavailable:
        config = None
    matches = []
    for event in selected:
        # 自动刷新仅查缓存，未启用模型时仍可使用原规则页。
        if config and config.configured:
            event["batch"] = read(location(stock, event, config), cutoff)
        event["stage"] = project_stage(event["evidence"])
        event["progress"] = project_history(event, events)
        history = similar(event, events, stock.name)
        event["history"] = history
        matches.extend(history)
    market = event_market(session, stock.symbol, cutoff, matches)
    return dict(symbol=stock.symbol, as_of=cutoff, version="rules-v2", scanned=min(count, 1000),
                truncated=count>1000, windows=windows, events=selected, market=market)
