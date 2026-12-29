import json
from dotenv import load_dotenv
from pathlib import Path
load_dotenv(Path(__file__).resolve().parents[1]/".env")
from sqlalchemy import text
from app.core.database import get_engine
qs=[
"select count(*) from fact_a_stock_quote where symbol like 'BSE:%'",
"select symbol,name from dim_instrument where symbol like 'BSE:%' order by symbol limit 7",
"select count(*) from fact_hk_stock_daily_bar where symbol='HKEX:00700' and adjust_mode='none' and trade_date between '2025-11-05' and '2026-11-05'",
"select report_period,report_type,source,currency from fact_financial_report f join dim_instrument d on f.instrument_id=d.instrument_id where d.symbol='HKEX:00700' order by report_period desc limit 12",
"select count(*) from dim_instrument where market='HK' and (name ilike '%ETF%' or name like '%基金%' or name like '%做空%' or name like '%杠杆%')",
]
with get_engine().connect() as c:
 for q in qs:
  try: print('SQL',q,json.dumps([dict(r) for r in c.execute(text(q)).mappings().all()],ensure_ascii=False,default=str),flush=True)
  except Exception as e:print('ERR',str(e)[:200])
