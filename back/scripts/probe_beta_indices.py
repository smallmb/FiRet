import json
from dotenv import load_dotenv
from app.core.database import get_engine
from sqlalchemy import text
load_dotenv(".env")
with get_engine().connect() as con:
 for q in ["select symbol,name from dim_mainland_index limit 15","select symbol,name from dim_hk_index where symbol like '%HSI%' limit 12","select symbol,count(*) n from fact_mainland_index_daily_bar group by symbol order by n desc limit 5","select symbol,count(*) n from fact_hk_index_daily_bar group by symbol order by n desc limit 5"]:
  print(json.dumps([dict(x) for x in con.execute(text(q)).mappings().all()],ensure_ascii=False,default=str))
