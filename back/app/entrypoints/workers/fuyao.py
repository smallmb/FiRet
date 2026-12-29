"""Optional source, isolated from existing collectors; one bounded request at a time."""
from __future__ import annotations
import argparse,time,logging
from datetime import datetime,date,timedelta,timezone,time as day_time
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import select,text,func
from sqlalchemy.dialects.postgresql import insert
from app.platform.database import get_engine
from app.platform.collector_lock import collector_lock
from app.modules.quotes.trading_calendar import completed_daily_date,collection_window
from app.adapters.fuyao.client import get,thscode,ProviderError,ENDPOINTS
from app.adapters.fuyao.credentials import read_key
from app.modules.data_sources.fuyao_models import task, raw
from app.adapters.fuyao.normalize import millis,finite,bars,groups,news,SH,FIN,annual_records,primary_industry
from app.modules.quotes.ingestion import insert_missing_daily_bars
from app.modules.fundamentals.ingestion import insert_annual_metrics
from app.modules.classification.ingestion import save_ths_industry
from app.modules.data_sources.fuyao_tasks import now,seed,due,mark,stage,KINDS,SIZE,DAYS

LOG=logging.getLogger(__name__)
def ms(day):return int(datetime.combine(day,day_time.min,tzinfo=SH).timestamp()*1000)








def process(key,kind,tasks):
    if not tasks:return
    codes={thscode(t["symbol"]):t for t in tasks};joined=",".join(codes)
    params={"thscodes":joined}
    if kind=="industry":params={"thscode":joined} # all four source categories
    if kind in FIN:params.update(period="annual",limit=5)
    if kind=="history":
        end=completed_daily_date("SSE:600519",now());start=end-timedelta(days=400)
        params.update(interval="1d",start=ms(start),end=ms(end),adjust="none")
    if kind=="news":params={"thscode":joined,"offset":tasks[0]["cursor"] or "first","size":100}
    data=get(key,kind,params)
    if kind=="news":
        t=tasks[0];articles,links=news(data,t["symbol"])
        count=0
        if articles:
            from app.modules.news.collector import persist_articles
            result=persist_articles("fuyao_stock_news","同花顺个股新闻","CN","https://fuyao.aicubes.cn/","Fuyao",articles,verified_links=links)
            count=result["articles"]
        cursor=data.get("offset")
        more=data.get("has_more") is True and isinstance(cursor,str) and 0<len(cursor)<=1024 and cursor!=params["offset"] and bool(articles)
        # Stop at 365 days, retain real older timestamps if source returned them in page.
        more=more and min(a["published_at"] for a in articles)>now()-timedelta(days=365)
        with get_engine().begin() as c:
            mark(c,t,"partial" if more else "done" if articles else "empty",count,cursor if more else None,
                 delay=timedelta(minutes=3) if more else timedelta(days=14))
        return
    result=groups(data,codes)
    with get_engine().begin() as c:
        c.exec_driver_sql("SET LOCAL statement_timeout='40s'")
        for code,t in codes.items():
            item=result.get(code)
            if item is None:mark(c,t,"empty",delay=timedelta(hours=12));continue
            count=valid=0;symbol=t["symbol"]
            if kind=="history":
                if data.get("adjust")!="none" or data.get("interval")!="1d":raise ValueError("unexpected history adjustment")
                count,valid=insert_missing_daily_bars(c,symbol,bars(item.get("item",[]),start,end),provider="Fuyao",source_api=ENDPOINTS["history"])
            elif kind in FIN:
                stage(c,kind,symbol,item,millis(item.get("timestamp")))
                count,valid=insert_annual_metrics(c,symbol,annual_records(kind,symbol,item.get("item",[])),source="Fuyao:financials")
            elif kind=="industry":
                stage(c,kind,symbol,item,None)
                count=save_ths_industry(c,symbol,primary_industry(item),source_api=ENDPOINTS["industry"]);valid=len(item.get("index_list") or [])
            elif kind=="valuation":
                # Batch maximum is not a per-security trade date. Keep provenance separately.
                stage(c,kind,symbol,item,millis(data.get("timestamp")))
                count=valid=int(any(finite(item.get(k)) is not None for k in ("pe_ttm","pe_mrq","pb_mrq","ps_ttm","pcf_ttm")))
            mark(c,t,"done" if valid else "empty",count,delay=None if valid else timedelta(hours=12))
    LOG.info("Fuyao %s processed %s securities",kind,len(tasks))

def cycle(key,kind):
    tasks=due(kind)
    if not tasks:return
    try:process(key,kind,tasks)
    except ProviderError as exc:
        code=exc.code
        if code in (2001,2003,401,403):raise
        # Per-capability permissions or throttling pause the whole capability, not every ticker individually.
        with get_engine().begin() as c:
            if code in (2004,4001,429):
                c.execute(task.update().where(task.c.capability==kind,task.c.next_run_at<=now()).values(
                    next_run_at=now()+timedelta(minutes=30 if code==2004 else 5),status="deferred",last_error=str(code)))
            else:
                for t in tasks:mark(c,t,"retry",cursor=t["cursor"],error=str(code),delay=timedelta(minutes=min(60,2**min(t["attempts"]+1,6))))
        LOG.warning("Fuyao %s code=%s",kind,code)
    except Exception as exc:
        # No raw payload, secret or traceback in operator logs.
        with get_engine().begin() as c:
            for t in tasks:mark(c,t,"retry",cursor=t["cursor"],error=type(exc).__name__,delay=timedelta(minutes=15))
        LOG.warning("Fuyao %s processing error: %s",kind,type(exc).__name__)

def main():
    load_dotenv(Path(__file__).resolve().parents[3]/".env")
    p=argparse.ArgumentParser();p.add_argument("--schedule",action="store_true");args=p.parse_args()
    logging.basicConfig(level=logging.INFO)
    with collector_lock(734120261120) as acquired:
        if not acquired:return 1
        last_seed=0;last_key=None;pos=0
        while True:
            try:key=read_key()
            except Exception:key=None;LOG.warning("Fuyao credential inaccessible")
            if not key:
                if last_key is not None or last_seed==0:LOG.info("Fuyao idle: API key not configured")
                last_key=None;last_seed=-1
                if not args.schedule:return 0
                time.sleep(15);continue
            if key!=last_key or time.monotonic()-last_seed>=21600:
                LOG.info("Fuyao seed universe=%s",seed());last_seed=time.monotonic();last_key=key
            try:
                cycle(key,KINDS[pos%len(KINDS)]);pos+=1
            except ProviderError as exc:
                LOG.warning("Fuyao authentication paused, code=%s",exc.code)
                time.sleep(300)
            except Exception as exc:
                LOG.warning("Fuyao worker deferred: %s",type(exc).__name__);time.sleep(30)
            if not args.schedule:return 0
            busy=any(collection_window(s,now()) for s in ("SSE:600519","HKEX:00700"))
            time.sleep(10 if busy else 5)
if __name__=="__main__":raise SystemExit(main())
