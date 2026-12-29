import datetime,json
from dotenv import load_dotenv
from sqlalchemy import text
from app.core.database import get_engine
load_dotenv(".env")
with get_engine().connect() as c:
 for q in [
  "select current_date as db_today,now() as db_time",
  "select source,count(*) filter(where disclosure_date>current_date) future,count(*) filter(where disclosure_date is null) no_date,count(*) n from fact_financial_report group by source order by n desc",
  "select r.source,max(r.report_period) latest, min(r.report_period) earliest from fact_financial_report r group by r.source order by latest desc",
  "select metric_code,default_unit from dim_financial_metric order by metric_code",
 ]:
  try:print(json.dumps([dict(a) for a in c.execute(text(q)).mappings().all()],ensure_ascii=False,default=str),flush=True)
  except Exception as e:print(type(e).__name__,str(e)[:300])
