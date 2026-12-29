"""Capture a bounded market cohort; never update closing quotes or daily K lines."""
from __future__ import annotations
import argparse,asyncio,logging,math,re
from datetime import datetime,time,timedelta,timezone
from pathlib import Path
from dotenv import load_dotenv
import httpx
from sqlalchemy import select
from app.platform.database import get_engine
from app.platform.collector_lock import collector_lock
from app.modules.quotes.trading_calendar import SHANGHAI,collection_window,_calendar,session_close_at
from app.adapters.akshare.timestamped_quotes import fetch_timestamped_quotes
from app.modules.quotes.snapshot_model import snapshot
from app.modules.quotes.retention import prune_delayed_snapshots
from app.modules.instruments.exchange_models import AStockDimension, HKStockDimension
from app.platform.sync_log import log_sync

LOGGER=logging.getLogger(__name__)
DELAY=timedelta(minutes=15)
MAX_AGE=timedelta(minutes=8)
MAX_SECONDS=240

def validated_row(row,day,opening,observed,provider,api,*,closing=False):
    raw=str(row.get("as_of") or "")
    if not re.match(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}",raw):return None
    try:
        stamp=datetime.fromisoformat(raw)
        if stamp.tzinfo is None:return None
        max_age=timedelta(minutes=25) if row.get("symbol","").startswith("HKEX:") else MAX_AGE
        if stamp.astimezone(SHANGHAI).date()!=day or stamp<opening or stamp>observed:return None
        # 收盘报价的原始时点可能固定在收盘，发布仍从本次采集结束后计算。
        if not closing and stamp<observed-max_age:return None
        if any(not math.isfinite(float(row[k])) for k in ("price","previous_close","change","change_percent","volume","turnover")):return None
        if min(row["price"],row["previous_close"])<=0 or min(row["volume"],row["turnover"])<0:return None
        for k in ("open","high","low"):
            if row.get(k) is not None and not math.isfinite(float(row[k])):return None
    except (TypeError,ValueError,KeyError):return None
    return {**row,"as_of":stamp.astimezone(SHANGHAI).isoformat(),"provider":provider,
            "source_api":api,"fetched_at":observed.isoformat(),"volume_unit":"share"}

def source_window(symbol, now):
    """港股主源本身延时，按其交易时钟覆盖开收盘及午休，发布仍从实际采集完成起算。"""
    if not symbol.startswith("HKEX:"):
        local=now.astimezone(SHANGHAI)
        calendar=_calendar("CN")
        day=local.date().isoformat()
        if not calendar.is_session(day):
            return False
        close=calendar.session_close(day).to_pydatetime().astimezone(SHANGHAI)
        # 保留原有盘中窗口，并允许收盘满十五分钟后补采当日收盘截面。
        return collection_window(symbol,now) or close+DELAY<=local and local.time()<time(18,0)
    source_time = now - DELAY if symbol.startswith("HKEX:") else now
    return collection_window(symbol, source_time)


async def capture(market):
    started=datetime.now(timezone.utc)
    rep="HKEX:00700" if market=="HKEX" else "SSE:600519"
    if not source_window(rep,started):return {"market":market,"status":"outside_session"}
    day=started.astimezone(SHANGHAI).date()
    close=session_close_at(rep,day.isoformat())
    closing_cn=market=="CN" and started>=close+DELAY
    opening=close if closing_cn else _calendar(market).session_open(day.isoformat()).to_pydatetime()
    model=HKStockDimension if market=="HKEX" else AStockDimension
    with get_engine().connect() as c:
        symbols=list(c.scalars(select(model.symbol).where(model.is_active.is_(True)).order_by(model.symbol)))
        if closing_cn:
            # 当天已有收盘截面时停止整市场采集。
            captured=c.scalar(select(snapshot.c.batch_id).where(
                snapshot.c.market==market,snapshot.c.trade_date==day,snapshot.c.source_min_at>=close).limit(1))
            if captured:
                return {"market":market,"status":"already_captured"}
    # Rotate start position when a source slows down; never blend batches from prior sweeps.
    if symbols:
        shift=(int(started.timestamp())//60*100)%len(symbols)
        symbols=symbols[shift:]+symbols[:shift]
    requested=0;rows={};failures=0
    semaphore=asyncio.Semaphore(4)

    async def collect(batch):
        """限制并发读取带原始时间戳的报价，完成后合并到本次独立快照。"""
        nonlocal requested,failures
        async with semaphore:
            if failures>=4 or not source_window(rep,datetime.now(timezone.utc)):
                return
            requested+=len(batch)
            try:
                groups=await fetch_timestamped_quotes(batch,client=client)
                observed=datetime.now(timezone.utc)
                for provider,api,items in groups:
                    for q in items:
                        valid=validated_row(q,day,opening,observed,provider,api,closing=closing_cn)
                        if valid and q["symbol"] in batch:rows[q["symbol"]]=valid
            except Exception:
                failures+=1

    async with httpx.AsyncClient(timeout=8,headers={"Referer":"https://gu.qq.com"}) as client:
        tasks=[asyncio.create_task(collect(symbols[i:i+100])) for i in range(0,len(symbols),100)]
        try:
            async with asyncio.timeout(MAX_SECONDS):
                await asyncio.gather(*tasks)
        except TimeoutError:
            for task in tasks:
                if not task.done():task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)
    finished=datetime.now(timezone.utc)
    if rows:
        times=[datetime.fromisoformat(q["as_of"]) for q in rows.values()]
        with get_engine().begin() as c:
            c.execute(snapshot.insert().values(market=market,trade_date=day,started_at=started,finished_at=finished,
                publish_at=finished+DELAY,source_min_at=min(times),source_max_at=max(times),universe_count=len(symbols),
                requested_count=requested,row_count=len(rows),payload=list(rows.values())))
        prune_delayed_snapshots(market, finished)
    status="success" if rows and len(rows)==len(symbols) else "partial" if rows else "failed"
    log_sync("delayed_quotes:"+market,status,started,finished,len(rows),f"requested={requested}/{len(symbols)} failures={failures}; publish_at={(finished+DELAY).isoformat()}")
    return {"market":market,"status":status,"rows":len(rows),"requested":requested,"universe":len(symbols),"publish_at":(finished+DELAY).isoformat()}

def run(market):
    try:print(capture_sync(market),flush=True)
    except Exception:LOGGER.exception("delayed capture %s",market)

def capture_sync(market):return asyncio.run(capture(market))

def main():
    load_dotenv(Path(__file__).resolve().parents[3]/".env")
    parser=argparse.ArgumentParser();parser.add_argument("--schedule",action="store_true");parser.add_argument("--market",choices=("CN","HKEX"),default="CN");args=parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    logging.getLogger('httpx').setLevel(logging.WARNING)
    with collector_lock(734120261119) as acquired:
        if not acquired:return 1
        if not args.schedule:run(args.market);return 0
        from apscheduler.schedulers.blocking import BlockingScheduler
        scheduler=BlockingScheduler(timezone="Asia/Shanghai")
        now=datetime.now(timezone.utc)
        for market,offset in (("CN",1),("HKEX",30)):
            scheduler.add_job(run,"interval",minutes=1,args=[market],id="delayed-"+market,max_instances=1,coalesce=True,
                              misfire_grace_time=30,next_run_time=now+timedelta(seconds=offset))
        from app.platform.collector_health import monitor_scheduler
        monitor_scheduler(scheduler)
        scheduler.start()
    return 0
if __name__=="__main__":raise SystemExit(main())
