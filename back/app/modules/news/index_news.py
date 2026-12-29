"""指数新闻按证券关联和常用名称检索，在分页前排除未发布文章。"""

from sqlalchemy import func, or_, select
from app.modules.instruments.instrument_model import InstrumentDimension
from app.modules.news.models import NewsArticle, NewsInstrumentRelation

# 简称仅用于检索，不能据此写入证券关系或改变原始标题。
ALIASES = {
    "SSE:000001": ("沪指", "上证综指", "上证综合指数", "上证指数"),
    "SZSE:399001": ("深成指", "深证成指"),
    "HKEX:HSI": ("恒指", "恒生指数"),
}


def for_index(session, query, symbol):
    index = session.scalar(select(InstrumentDimension).where(
        InstrumentDimension.instrument_type == "index", InstrumentDimension.symbol == symbol,
    ))
    if index is None:
        return None
    linked = select(NewsInstrumentRelation.article_id).where(
        NewsInstrumentRelation.instrument_id == index.instrument_id,
        NewsInstrumentRelation.article_id == NewsArticle.article_id,
    ).exists()
    names = {index.name, *ALIASES.get(symbol, ())}
    mentions = [NewsArticle.title.contains(name, autoescape=True)
                for name in names if name and len(name) >= 2 and not name.isdigit()]
    return query.where(NewsArticle.published_at <= func.now(), or_(linked, *mentions))
