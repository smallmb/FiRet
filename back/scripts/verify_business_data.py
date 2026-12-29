"""Read-only acceptance checks for the incrementally added business data and APIs."""
import json
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1]/".env")
from fastapi.testclient import TestClient
from sqlalchemy import text
from app.core.database import get_engine
from main import app

tables=["dim_company_profile","fact_shareholder_holding","fact_financial_report",
"fact_financial_metric","fact_valuation_daily","dim_news_source","fact_news_article",
"rel_news_stock","fact_technical_indicator","fact_technical_rating","fact_news_sentiment"]
with get_engine().connect() as c:
    counts={t:c.execute(text("select count(*) from public."+t)).scalar_one() for t in tables}
    counts["alembic_version"]=c.execute(text("select version_num from alembic_version")).scalar_one()
print("COUNTS",json.dumps(counts,ensure_ascii=False),flush=True)
client=TestClient(app)
paths=[
"/api/v1/health",
"/api/v1/news",
"/api/v1/news/sources",
"/api/v1/news/articles",
"/api/v1/stocks/SSE:600036/fundamentals",
"/api/v1/stocks/HKEX:00700/fundamentals",
"/api/v1/stocks/SSE:600036/financials",
"/api/v1/stocks/SSE:600036/shareholders",
"/api/v1/stocks/SSE:600036/technical-rating?interval=1D",
"/api/v1/stocks/HKEX:00700/indicators?interval=1W",
"/api/v1/stocks/HKEX:00700/technical-rating?interval=1Y",
"/api/v1/stocks/HKEX:00700/bars?interval=1Y",
"/api/v1/stocks/HKEX:00700/valuation-history?limit=5",
"/api/v1/stocks/HKEX:00700/financial-trends",
"/api/v1/stocks/HKEX:00700/risk-statistics",
"/api/v1/stocks/SSE:600036/risk-statistics",
"/api/v1/stocks/BSE:920000/fundamentals",
"/api/v1/stocks/HKEX:00700/listing",
"/api/v1/stocks/HKEX:00700/dividends",
"/api/v1/stocks/HKEX:00700/shareholders",
]
for path in paths:
    try:
        r=client.get(path)
        payload=r.json()
        print("API",r.status_code,path,"keys=",list(payload)[:12],
              "count=",payload.get("count",len(payload.get("items",[]))),
              "mode=",payload.get("data_mode"),flush=True)
    except Exception as e:
        print("API_ERROR",path,type(e).__name__,str(e)[:200],flush=True)
