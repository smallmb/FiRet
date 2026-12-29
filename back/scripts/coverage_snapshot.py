"""Read-only snapshot of market coverage and batch candidates."""
import json
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import text
load_dotenv(Path(__file__).resolve().parents[1]/".env")
from app.core.database import get_engine
queries={
"market_universe":"""SELECT market, count(*) total, count(*) FILTER (WHERE is_active) active,
  count(*) FILTER (WHERE symbol LIKE 'BSE:%') bse
  FROM dim_instrument WHERE instrument_type='stock' GROUP BY market""",
"covered":"""SELECT d.market, count(*) total,
  count(*) FILTER (WHERE p.instrument_id IS NOT NULL) profile,
  count(*) FILTER (WHERE f.instrument_id IS NOT NULL) financial,
  count(*) FILTER (WHERE v.instrument_id IS NOT NULL) valuation,
  count(*) FILTER (WHERE h.instrument_id IS NOT NULL) shareholders,
  count(*) FILTER (WHERE t.instrument_id IS NOT NULL) technical
FROM dim_instrument d
LEFT JOIN dim_company_profile p ON p.instrument_id=d.instrument_id
LEFT JOIN (SELECT DISTINCT instrument_id FROM fact_financial_report WHERE source LIKE 'AKShare:stock_financial%') f ON f.instrument_id=d.instrument_id
LEFT JOIN (SELECT DISTINCT instrument_id FROM fact_valuation_daily) v ON v.instrument_id=d.instrument_id
LEFT JOIN (SELECT DISTINCT instrument_id FROM fact_shareholder_holding) h ON h.instrument_id=d.instrument_id
LEFT JOIN (SELECT DISTINCT instrument_id FROM fact_technical_rating) t ON t.instrument_id=d.instrument_id
WHERE d.instrument_type='stock' GROUP BY d.market""",
"top_uncovered_cn":"""SELECT d.symbol,d.name,ROUND(q.turnover,0) turnover
 FROM dim_instrument d JOIN fact_a_stock_quote q ON q.symbol=d.symbol
 WHERE d.instrument_type='stock' AND d.market='CN' AND d.is_active
 AND (d.symbol LIKE 'SSE:%' OR d.symbol LIKE 'SZSE:%')
 AND NOT EXISTS(SELECT 1 FROM fact_financial_report f WHERE f.instrument_id=d.instrument_id AND f.source LIKE 'AKShare:stock_financial%')
 ORDER BY q.turnover DESC NULLS LAST LIMIT 15""",
"top_uncovered_hk":"""SELECT d.symbol,d.name,ROUND(q.turnover,0) turnover
 FROM dim_instrument d JOIN fact_hk_stock_quote q ON q.symbol=d.symbol
 WHERE d.instrument_type='stock' AND d.market='HK' AND d.is_active
 AND d.symbol LIKE 'HKEX:%'
 AND NOT EXISTS(SELECT 1 FROM fact_financial_report f WHERE f.instrument_id=d.instrument_id AND f.source LIKE 'AKShare:stock_financial%')
 ORDER BY q.turnover DESC NULLS LAST LIMIT 15"""
}
with get_engine().connect() as c:
 for name,q in queries.items():
  try: rows=[dict(x) for x in c.execute(text(q)).mappings().all()]
  except Exception as e: rows=[{"error":str(e)[:200]}]
  print(name,json.dumps(rows,ensure_ascii=False,default=str),flush=True)
