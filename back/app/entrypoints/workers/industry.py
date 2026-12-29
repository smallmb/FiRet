"""低频更新本地市场分析、TradingView分类和宏观数据。"""
import argparse, asyncio,logging
from datetime import datetime,timezone,timedelta
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy.dialects.postgresql import insert
from app.platform.collector_lock import collector_lock
from app.platform.database import get_engine
from app.modules.classification.classification import sync_classification, sync_cn_hierarchy
from app.modules.classification.tradingview import sync_tradingview_classification
from app.modules.market_analysis.tradingview_stats import sync_tradingview_industry_stats
from app.modules.macro.collector import sync_macro
from app.modules.classification.constituents import sync_constituents
from app.modules.market_analysis.breadth import sync_market_breadth
from app.modules.market_analysis.models import daily
from app.modules.market_analysis.statistics import snapshot
_last_close={}
from datetime import date

def local():
 from app.modules.quotes.trading_calendar import collection_window
 if any(collection_window(rep,datetime.now(timezone.utc)) for rep in ('SSE:600519','HKEX:00700')):return
 print("classification",sync_classification(),flush=True)
 # A股 TradingView 统计改为读取来源页面的午盘和收盘快照；本地聚合仅保留港股。
 for market in ("HKEX",):
  try:
   from app.modules.quotes.trading_calendar import completed_daily_date
   target=completed_daily_date('HKEX:00700' if market=='HKEX' else 'SSE:600519',datetime.now(timezone.utc))
   last=_last_close.get(market)
   if last and last[0]==target and datetime.now(timezone.utc)-last[1]<timedelta(hours=2):continue
   data=snapshot(market,closing_only=True)
   with get_engine().begin() as c:
    for item in data["industries"]:
     from sqlalchemy import text
     iid=c.execute(text("""SELECT d.industry_id FROM dim_industry d JOIN dim_industry p ON p.industry_id=d.parent_id
       WHERE d.name=:name AND p.name=:parent AND d.scheme_code=:scheme AND d.is_active LIMIT 1"""),
       dict(name=item["name"],parent=item.get("parent_name"),scheme="tradingview_cn" if market=="CN" else "hk_em_profile")).scalar()
     if iid is None:continue
     stmt=insert(daily).values(industry_id=iid,trade_date=date.fromisoformat(data["session_date"]),session_code="PM",payload=item,computed_at=datetime.now(timezone.utc))
     c.execute(stmt.on_conflict_do_update(index_elements=["industry_id","trade_date","session_code"],set_={"payload":stmt.excluded.payload,"computed_at":stmt.excluded.computed_at}))
   if data["industries"]:_last_close[market]=(target,datetime.now(timezone.utc))
   print(market,"industry",len(data["industries"]),flush=True)
  except Exception:logging.exception("market statistics %s",market)


def main():
 load_dotenv(Path(__file__).resolve().parents[3]/".env")
 p=argparse.ArgumentParser();p.add_argument("--schedule",action="store_true");a=p.parse_args()
 with collector_lock(734120261118) as acquired:
  if not acquired:return 1
  if not a.schedule:
   local()
   print("breadth",asyncio.run(sync_market_breadth()),flush=True)
   print("TradingView股票分类",sync_tradingview_classification(),flush=True)
   sync_macro()
   return 0
  from apscheduler.schedulers.blocking import BlockingScheduler
  from apscheduler.triggers.cron import CronTrigger
  from apscheduler.executors.pool import ThreadPoolExecutor
  sched=BlockingScheduler(timezone="Asia/Shanghai",executors={"default":ThreadPoolExecutor(2)})
  now=datetime.now(timezone.utc)
  sched.add_job(lambda: print("breadth",asyncio.run(sync_market_breadth()),flush=True),"interval",minutes=1,id="delayed-market-breadth",max_instances=1,coalesce=True,next_run_time=now+timedelta(seconds=10))
  sched.add_job(local,CronTrigger(hour=18,minute=20,timezone="Asia/Shanghai"),id="market-analysis",max_instances=1,coalesce=True,misfire_grace_time=7200)
  sched.add_job(sync_constituents,"interval",hours=24,id="index-constituents",max_instances=1,coalesce=True,next_run_time=now+timedelta(seconds=90))
  sched.add_job(sync_cn_hierarchy,"interval",hours=24,id="industry-taxonomy",max_instances=1,coalesce=True,next_run_time=now+timedelta(seconds=60))
  sched.add_job(sync_tradingview_classification,"interval",hours=24,id="tradingview-classification-cn",max_instances=1,coalesce=True,next_run_time=now+timedelta(minutes=3))
  sched.add_job(lambda: print("TradingView板块行业午盘快照",sync_tradingview_industry_stats("AM"),flush=True),
                CronTrigger(day_of_week="mon-fri",hour=11,minute=45,timezone="Asia/Shanghai"),
                id="tradingview-industry-stats-am",max_instances=1,coalesce=True,misfire_grace_time=7200)
  sched.add_job(lambda: print("TradingView板块行业收盘快照",sync_tradingview_industry_stats("PM"),flush=True),
                CronTrigger(day_of_week="mon-fri",hour=15,minute=15,timezone="Asia/Shanghai"),
                id="tradingview-industry-stats-pm",max_instances=1,coalesce=True,misfire_grace_time=7200)
  sched.add_job(sync_macro,CronTrigger(hour=18,minute=40,timezone="Asia/Shanghai"),id="macro",max_instances=1,coalesce=True,misfire_grace_time=7200)
  from app.platform.collector_health import monitor_scheduler
  monitor_scheduler(sched)
  sched.start()
 return 0
if __name__=="__main__":raise SystemExit(main())
