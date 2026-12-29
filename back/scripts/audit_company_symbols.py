import json
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1]/".env")
from sqlalchemy import text
from app.core.database import get_engine
with get_engine().connect() as c:
 rows=c.execute(text("""select d.symbol,d.name,p.legal_name,p.founded_on,p.source_api
 from dim_instrument d join dim_company_profile p on p.instrument_id=d.instrument_id
 where d.symbol in ('SZSE:300223','SSE:688825','HKEX:00100','SSE:600519')
 order by d.symbol""")).mappings().all()
 print(json.dumps([dict(r) for r in rows],ensure_ascii=False,default=str))
