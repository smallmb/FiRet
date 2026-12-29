"""按实际披露日期查询最近财报，保留每股收益币种及来源。"""
from sqlalchemy import text

from app.platform.database import get_engine


def recent_reports(market: str, limit: int):
    # 同一证券同一报告期只取最新披露版本，避免多来源重复展示。
    statement = text("""
        WITH reports AS (
            SELECT DISTINCT ON (r.instrument_id, r.report_period)
                i.symbol, i.name, r.report_period, r.disclosure_date,
                r.report_id, r.source, r.currency
            FROM fact_financial_report r
            JOIN dim_instrument i USING (instrument_id)
            WHERE i.instrument_type = 'stock' AND i.market = :market
              AND r.statement_scope = 'consolidated'
              AND r.disclosure_date <= (now() AT TIME ZONE 'Asia/Shanghai')::date
            ORDER BY r.instrument_id, r.report_period, r.disclosure_date DESC,
                     r.revision_no DESC, r.fetched_at DESC, r.report_id DESC
        )
        SELECT r.symbol, r.name, r.report_period, r.disclosure_date, r.source,
               m.metric_value AS eps, coalesce(m.reported_currency, r.currency) AS currency
        FROM reports r
        LEFT JOIN fact_financial_metric m ON m.report_id = r.report_id
          AND m.metric_code = 'eps_basic' AND m.segment_code = 'consolidated'
        ORDER BY r.disclosure_date DESC, r.report_period DESC, r.symbol
        LIMIT :limit
    """)
    with get_engine().connect() as connection:
        rows = connection.execute(statement, {"market": "HK" if market == "HKEX" else "CN", "limit": limit})
        return [dict(row) for row in rows.mappings()]
