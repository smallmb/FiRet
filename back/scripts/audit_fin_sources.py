from dotenv import load_dotenv
from app.core.database import get_engine
from sqlalchemy import text
load_dotenv(".env")
with get_engine().connect() as cn:
 r=cn.execute(text("select source,count(*) n,count(distinct instrument_id) instruments from fact_financial_report group by source order by n desc")).mappings().all()
 print(*[dict(z) for z in r],sep="\n")
 r=cn.execute(text("select metric_code,count(*) n from fact_financial_metric group by metric_code order by n desc")).mappings().all()
 print(*[dict(z) for z in r],sep="\n")
