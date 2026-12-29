"""市场总览只读已上市公司，不以首日收盘价代替发行价。"""

from sqlalchemy import func, select

from app.modules.instruments.instrument_model import InstrumentDimension
from app.modules.instruments.listing_model import SecurityListing
from app.modules.instruments.logos import local_logo_urls
from app.platform.database import get_session_factory


def recent_listings(market: str, limit: int) -> list[dict]:
    """按上市日期倒序保留本地资料来源，同日按交易所代码稳定排序。"""
    stock, listing = InstrumentDimension, SecurityListing
    statement = (
        select(stock.symbol, stock.name, listing.listing_date, listing.source_api, listing.fetched_at)
        .join(listing, stock.instrument_id == listing.instrument_id)
        .where(
            stock.market == ("HK" if market == "HKEX" else "CN"),
            stock.instrument_type == "stock",
            stock.security_kind == "company",
            stock.is_active.is_(True),
            listing.listing_date <= func.date(func.timezone("Asia/Shanghai", func.now())),
        )
        .order_by(listing.listing_date.desc(), stock.symbol)
        .limit(limit)
    )
    with get_session_factory()() as session:
        rows = session.execute(statement).mappings().all()
    logos = local_logo_urls([row["symbol"] for row in rows])
    return [{**row, "logo_url": logos.get(row["symbol"])} for row in rows]
