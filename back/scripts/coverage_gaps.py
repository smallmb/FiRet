"""Read-only, market-separated coverage audit and valuation sanity checks."""
from __future__ import annotations
import json
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import text
load_dotenv(Path(__file__).resolve().parents[1]/".env")
from app.core.database import get_engine

queries={
 "coverage":"""
 WITH u AS (
  SELECT instrument_id,symbol,market,security_kind,
   CASE WHEN symbol LIKE 'BSE:%' THEN 'BSE' ELSE market END AS segment
  FROM dim_instrument WHERE instrument_type='stock'
 ), p AS (SELECT DISTINCT instrument_id FROM dim_company_profile),
 f AS (SELECT DISTINCT instrument_id FROM fact_financial_report WHERE source LIKE 'AKShare:stock_financial%'),
 f_any AS (SELECT DISTINCT instrument_id FROM fact_financial_report),
 v AS (SELECT DISTINCT instrument_id FROM fact_valuation_daily),
 vh AS (SELECT DISTINCT instrument_id FROM fact_valuation_daily WHERE market_cap IS NOT NULL),
 h AS (SELECT DISTINCT instrument_id FROM fact_shareholder_holding),
 t AS (SELECT DISTINCT instrument_id FROM fact_technical_rating WHERE interval='1D')
 SELECT u.segment,count(*) universe, count(p.instrument_id) profiles,
  count(f.instrument_id) financial_abstract, count(f_any.instrument_id) any_financial,
  count(v.instrument_id) valuation, count(vh.instrument_id) valuation_with_cap,
  count(h.instrument_id) shareholder, count(t.instrument_id) technical
 FROM u LEFT JOIN p USING(instrument_id)
 LEFT JOIN f USING(instrument_id)
 LEFT JOIN f_any USING(instrument_id)
 LEFT JOIN v USING(instrument_id)
 LEFT JOIN vh USING(instrument_id)
 LEFT JOIN h USING(instrument_id)
 LEFT JOIN t USING(instrument_id)
 GROUP BY u.segment ORDER BY u.segment
 """,
 "table_counts":"""
 SELECT 'fact_financial_report' name,count(*) n FROM fact_financial_report UNION ALL
 SELECT 'fact_financial_metric',count(*) FROM fact_financial_metric UNION ALL
 SELECT 'fact_valuation_daily',count(*) FROM fact_valuation_daily UNION ALL
 SELECT 'fact_shareholder_holding',count(*) FROM fact_shareholder_holding UNION ALL
 SELECT 'fact_technical_rating',count(*) FROM fact_technical_rating UNION ALL
 SELECT 'dim_security_listing',count(*) FROM dim_security_listing UNION ALL
 SELECT 'fact_dividend_event',count(*) FROM fact_dividend_event
 """,
 "hk_trading_day_violations":"""
 SELECT count(*) violations FROM fact_valuation_daily v
 JOIN dim_instrument i USING(instrument_id)
 LEFT JOIN fact_hk_stock_daily_bar b ON b.symbol=i.symbol
  AND b.trade_date=v.trade_date AND b.adjust_mode='none'
 WHERE i.market='HK' AND b.id IS NULL
 """,
 "financial_negative_assets":"""
 SELECT count(*) AS violations FROM fact_financial_metric f
 JOIN fact_financial_report r USING(report_id)
 WHERE f.metric_code IN ('total_assets','total_liabilities') AND f.metric_value<0
 """,
}
def main():
    with get_engine().connect() as c:
        for name,q in queries.items():
            try: data=[dict(row) for row in c.execute(text(q)).mappings().all()]
            except Exception as err: data=[{"error":type(err).__name__+":"+str(err)[:200]}]
            print(name,json.dumps(data,ensure_ascii=False,default=str),flush=True)
if __name__=="__main__":main()
