import json
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1]/".env")
from sqlalchemy import text
from app.core.database import get_engine
with get_engine().connect() as c:
    for q in [
        "select s.source_code,count(*) n,min(a.published_at) oldest,max(a.published_at) newest from fact_news_article a join dim_news_source s on a.source_id=s.source_id group by s.source_code",
        "select a.title, s.source_name, a.published_at from fact_news_article a join dim_news_source s on s.source_id=a.source_id order by a.published_at desc limit 7",
        "select d.symbol, max(v.trade_date) last_date,count(*) n from fact_valuation_daily v join dim_instrument d on d.instrument_id=v.instrument_id group by d.symbol",
        "select d.symbol, max(r.report_period) last_report,count(*) n from fact_financial_report r join dim_instrument d on d.instrument_id=r.instrument_id group by d.symbol",
    ]:
        rows=c.execute(text(q)).mappings().all()
        print(json.dumps([dict(row) for row in rows],ensure_ascii=False,default=str),flush=True)
