"""读取单一指数最近可用的成分名单与广度，两个截面分别保留日期。"""

from datetime import date, datetime

from sqlalchemy import text

from app.modules.quotes.delayed_snapshot_repository import DELAY, market_rows
from app.modules.quotes.market_repository import get_quotes_for_symbols
from app.platform.database import get_engine


def index_detail(symbol: str, day: date) -> dict:
    """仅查询已生效的名单，不从交易所或代码前缀推测成分归属。"""
    params = {"symbol": symbol, "day": day}
    with get_engine().connect() as connection:
        members = connection.execute(text("""
            WITH eligible AS (
                SELECT symbol, snapshot_date, source_api
                FROM rel_index_constituent
                WHERE index_symbol = :symbol AND snapshot_date <= :day
                  AND (effective_date IS NULL OR effective_date <= :day)
            )
            SELECT m.symbol, i.name, m.snapshot_date, m.source_api
            FROM eligible m LEFT JOIN dim_instrument i ON i.symbol = m.symbol AND i.instrument_type='stock'
            WHERE m.snapshot_date = (SELECT max(snapshot_date) FROM eligible)
            ORDER BY m.symbol
        """), params).mappings().all()
        breadth = connection.execute(text("""
            SELECT payload FROM fact_index_breadth_daily
            WHERE index_symbol = :symbol AND trade_date <= :day
            ORDER BY trade_date DESC LIMIT 1
        """), params).scalar_one_or_none()

    return {
        "symbol": symbol,
        "as_of": members[0]["snapshot_date"] if members else None,
        "sources": sorted({row["source_api"] for row in members if row["source_api"]}),
        "members": [{"symbol": row["symbol"], "name": row["name"]} for row in members],
        "breadth": breadth,
    }


def priced_members(detail: dict, day: date, now: datetime) -> list[dict]:
    """以已生效的成分为主表。估值与行情独立取数，缺少行情也保留该成分。"""
    members = detail["members"]
    if not members:
        return []
    symbols = [item["symbol"] for item in members]
    with get_engine().connect() as connection:
        values = connection.execute(text("""
            SELECT i.symbol, v.trade_date AS valuation_date, v.currency AS valuation_currency,
                   v.market_cap, v.pe_ttm, v.dividend_yield_percent, v.source_api AS valuation_source
            FROM dim_instrument i
            JOIN LATERAL (
                SELECT trade_date, market_cap, pe_ttm, dividend_yield_percent, currency, source_api
                FROM fact_valuation_daily
                WHERE instrument_id = i.instrument_id AND trade_date <= :day
                  AND fetched_at <= :cutoff AND currency = i.currency
                ORDER BY trade_date DESC LIMIT 1
            ) v ON true
            WHERE i.instrument_type = 'stock' AND i.symbol = ANY(:symbols)
        """), {"symbols": symbols, "day": day, "cutoff": now - DELAY}).mappings().all()
    valuations = {row["symbol"]: dict(row) for row in values}
    # 仅通过发布规则筛选后的行情才能进入响应，不直接返回原始报价。
    raw = {row["symbol"]: row for row in get_quotes_for_symbols(symbols)}
    quotes = {}
    fields = ("price", "currency", "change_percent", "volume", "volume_unit", "as_of", "provider", "source_api")
    for market in ("CN", "HKEX"):
        group = [raw.get(item["symbol"], item) for item in members
                 if item["symbol"].startswith("HKEX:") == (market == "HKEX")]
        if group:
            _, rows, _ = market_rows(group, market, now)
            quotes.update({row["symbol"]: {key: row.get(key) for key in fields} for row in rows})
    return [{**item, **valuations.get(item["symbol"], {}), **quotes.get(item["symbol"], {})}
            for item in members]
