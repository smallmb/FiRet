"""Read-only PostgreSQL audit for market coverage and unsupported-data claims."""
import json
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import text
load_dotenv(Path(__file__).resolve().parents[1]/".env")
from app.core.database import get_engine
tables=("dim_instrument","dim_company_profile","dim_security_listing",
 "fact_dividend_event","fact_financial_report","fact_financial_metric",
 "fact_valuation_daily","fact_shareholder_holding","fact_technical_rating")
queries={
 "coverage":"""
 SELECT CASE WHEN d.symbol LIKE 'BSE:%' THEN 'BSE' ELSE d.market END AS market,
 COUNT(*) AS instruments,
 COUNT(*) FILTER(WHERE p.instrument_id IS NOT NULL) AS profiles,
 COUNT(*) FILTER(WHERE l.instrument_id IS NOT NULL) AS listings,
 COUNT(*) FILTER(WHERE f.instrument_id IS NOT NULL) AS financial_reports,
 COUNT(*) FILTER(WHERE v.instrument_id IS NOT NULL) AS valuation,
 COUNT(*) FILTER(WHERE h.instrument_id IS NOT NULL) AS holder_records,
 COUNT(*) FILTER(WHERE dv.instrument_id IS NOT NULL) AS dividends,
 COUNT(*) FILTER(WHERE t.instrument_id IS NOT NULL) AS technical_ratings
 FROM dim_instrument d
 LEFT JOIN dim_company_profile p ON d.instrument_id=p.instrument_id
 LEFT JOIN dim_security_listing l ON d.instrument_id=l.instrument_id
 LEFT JOIN (SELECT DISTINCT instrument_id FROM fact_financial_report) f ON d.instrument_id=f.instrument_id
 LEFT JOIN (SELECT DISTINCT instrument_id FROM fact_valuation_daily) v ON d.instrument_id=v.instrument_id
 LEFT JOIN (SELECT DISTINCT instrument_id FROM fact_shareholder_holding) h ON d.instrument_id=h.instrument_id
 LEFT JOIN (SELECT DISTINCT instrument_id FROM fact_dividend_event) dv ON d.instrument_id=dv.instrument_id
 LEFT JOIN (SELECT DISTINCT instrument_id FROM fact_technical_rating) t ON d.instrument_id=t.instrument_id
 WHERE d.instrument_type='stock'
 GROUP BY CASE WHEN d.symbol LIKE 'BSE:%' THEN 'BSE' ELSE d.market END
 ORDER BY market
 """,
 "bse_report_periods":"""
 SELECT r.report_period, COUNT(DISTINCT r.instrument_id) AS stocks,COUNT(*) AS reports
 FROM fact_financial_report r JOIN dim_instrument d ON d.instrument_id=r.instrument_id
 WHERE d.symbol LIKE 'BSE:%' AND r.source='AKShare:stock_zcfz_bj_em'
 GROUP BY r.report_period ORDER BY r.report_period DESC
 """,
 "hk_valuation_trading_day_check":"""
 SELECT COUNT(*) AS valuations_without_trading_day
 FROM fact_valuation_daily v JOIN dim_instrument d ON d.instrument_id=v.instrument_id
 WHERE d.market='HK' AND NOT EXISTS(
 SELECT 1 FROM fact_hk_stock_daily_bar b WHERE b.symbol=d.symbol AND b.trade_date=v.trade_date
 AND b.adjust_mode='none'
 )
 """,
 "hk_valuation_samples":"""
 SELECT d.symbol,COUNT(*) AS rows,MAX(v.trade_date) AS latest,
 MAX(v.market_cap) FILTER (WHERE v.trade_date='2026-11-04') AS mcap_20261104
 FROM fact_valuation_daily v JOIN dim_instrument d ON d.instrument_id=v.instrument_id
 WHERE d.market='HK' GROUP BY d.symbol ORDER BY rows DESC LIMIT 12
 """,
 "dividend_quality":"""
 SELECT COUNT(*) AS events,
 COUNT(*) FILTER(WHERE cash_dividend_per_share < 0) AS negative_cash,
 COUNT(*) FILTER(WHERE cash_dividend_per_share IS NOT NULL) AS parsed_cash,
 COUNT(*) FILTER(WHERE currency IS NULL AND cash_dividend_per_share IS NOT NULL) AS cash_currency_missing
 FROM fact_dividend_event
 """,
 "hk_period_types":"""
 SELECT r.report_type,COUNT(*) AS n,COUNT(DISTINCT r.instrument_id) AS stocks
 FROM fact_financial_report r JOIN dim_instrument d ON r.instrument_id=d.instrument_id
 WHERE d.market='HK' GROUP BY r.report_type ORDER BY n DESC
 """
}
with get_engine().connect() as c:
 print("TABLES",json.dumps({t:c.execute(text('SELECT count(*) FROM '+t)).scalar_one() for t in tables}),flush=True)
 for title,sql in queries.items():
  try:rows=[dict(x) for x in c.execute(text(sql)).mappings()]
  except Exception as exc:rows=[{"error":type(exc).__name__+":"+str(exc)[:160]}]
  print(title,json.dumps(rows,ensure_ascii=False,default=str),flush=True)
