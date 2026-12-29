"""Read-only BSE/HK completeness and duplicate reporting metadata audit."""
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1]/".env")
from sqlalchemy import text
from app.core.database import get_engine
qs={
 "bse":"select count(distinct instrument_id) from fact_financial_report f join dim_instrument d using (instrument_id) where d.symbol like 'BSE:%'",
 "hk_valuation":"select count(distinct d.symbol),count(*) from fact_valuation_daily v join dim_instrument d using (instrument_id) where d.market='HK'",
 "hk_market_cap":"select count(*) from fact_valuation_daily v join dim_instrument d using (instrument_id) where d.market='HK' and v.market_cap is not null",
 "duplicated_hk_reports":"select d.symbol,r.report_period,count(*) n,array_agg(r.report_type||':'||r.source) examples from fact_financial_report r join dim_instrument d using(instrument_id) where d.market='HK' group by d.symbol,r.report_period having count(*)>1 order by n desc limit 10",
 "status":"select d.market,d.security_kind,count(*) from dim_instrument d group by d.market,d.security_kind order by d.market,count(*) desc",
}
with get_engine().connect() as c:
 for name,q in qs.items():
  try:
   rows=c.execute(text(q)).fetchall()
   print(name,rows,flush=True)
  except Exception as exc:print(name,type(exc).__name__,str(exc)[:200],flush=True)
