import json
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1]/".env")
from sqlalchemy import text
from app.core.database import get_engine
q=["select count(*) from dim_security_listing","select count(*) from fact_dividend_event","select security_kind,count(*) from dim_instrument group by security_kind order by count(*) desc","select count(*) from fact_valuation_daily where currency='HKD'"]
with get_engine().connect() as c:
 for s in q:
  print(s,json.dumps([dict(x) for x in c.execute(text(s)).mappings().all()],ensure_ascii=False,default=str))
