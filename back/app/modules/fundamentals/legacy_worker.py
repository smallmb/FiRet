"""Resumable, continuous full-market non-AI fundamentals crawler for CN/BSE/HK.

No stock-count cap: all eligible instruments are queued, then refreshed periodically.
Network calls remain serialized with a respectful minimum interval and backoff.
To inspect: python -m scripts.full_market_fundamentals --status
To stop:    python -m scripts.full_market_fundamentals --stop
"""
from __future__ import annotations
import argparse
import itertools
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from sqlalchemy import text
from dotenv import load_dotenv

ROOT=Path(__file__).resolve().parents[3]
load_dotenv(ROOT/".env")
from app.platform.database import get_engine
from app.platform.collector_lock import collector_lock
from app.modules.data_sources.roles import FUNDAMENTALS_PARENT_LOCK
from app.modules.fundamentals.financials import run
from scripts.expand_coverage import is_company

VAR=ROOT/"var"
STATE=VAR/"full_market_fundamentals.sqlite3"
STATUS=VAR/"full_market_fundamentals_status.json"
STOP=VAR/"full_market_fundamentals.stop"
LOCK=VAR/"full_market_fundamentals.lock"
LOGDIR=VAR/"logs"
KINDS_CN=("financial_metrics","profile","valuation_rows","balance_metrics",
          "shareholder_rows","listing","dividends","technical")
KINDS_BSE=KINDS_CN
KINDS_HK=("financial_metrics","profile","financial_periods","valuation_rows",
          "balance_metrics","listing","dividends","technical")
UTC=timezone.utc

def utcnow():
    return datetime.now(UTC)

def iso(dt=None):
    return (dt or utcnow()).isoformat(timespec="seconds")

def init():
    VAR.mkdir(parents=True,exist_ok=True)
    LOGDIR.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(str(STATE),timeout=30)
    con.row_factory=sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=30000")
    con.execute("""CREATE TABLE IF NOT EXISTS crawl_task(
      symbol TEXT NOT NULL,kind TEXT NOT NULL,market TEXT NOT NULL,
      priority INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'pending',
      attempts INTEGER NOT NULL DEFAULT 0,rows_written INTEGER NOT NULL DEFAULT 0,
      next_try_at TEXT NOT NULL DEFAULT '',completed_at TEXT,
      last_error TEXT,last_started_at TEXT,
      PRIMARY KEY(symbol,kind)
    )""")
    con.execute("CREATE INDEX IF NOT EXISTS ix_crawl_task_due ON crawl_task(status,next_try_at,priority)")
    con.commit()
    return con

def stats(con):
    return {str(r["status"]):r["n"] for r in con.execute(
        "SELECT status,count(*) n FROM crawl_task GROUP BY status")}

def snapshot(con,extra=None):
    data={"at":iso(),"tasks":stats(con),"state_file":str(STATE)}
    if STATUS.exists():
        try:
            old=json.loads(STATUS.read_text(encoding="utf-8"))
            for k in ("pid","started_at","current","last_success","last_error","last_result","processed_in_session"):
                if k in old:data[k]=old[k]
        except (OSError,ValueError):pass
    data.update(extra or {})
    tmp=STATUS.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,default=str,indent=2),encoding="utf-8")
    os.replace(tmp,STATUS)
    return data

def db_coverage():
    with get_engine().connect() as db:
        assets=db.execute(text("""SELECT i.instrument_id,i.symbol,i.market,i.name,i.security_kind,
             COALESCE(a.turnover,h.turnover,0) AS turnover
           FROM dim_instrument i
           LEFT JOIN fact_a_stock_quote a ON a.symbol=i.symbol
           LEFT JOIN fact_hk_stock_quote h ON h.symbol=i.symbol
           WHERE i.instrument_type='stock' AND i.is_active IS TRUE""")).mappings().all()
        def ids(sql):
            return {x[0] for x in db.execute(text(sql)).all()}
        found={
            "profile":ids("SELECT instrument_id FROM dim_company_profile WHERE legal_name IS NOT NULL"),
            "valuation_cn":ids("SELECT instrument_id FROM fact_valuation_daily GROUP BY instrument_id"),
            "valuation_hk":ids("SELECT instrument_id FROM fact_valuation_daily WHERE market_cap IS NOT NULL GROUP BY instrument_id"),
            "shareholders":ids("SELECT instrument_id FROM fact_shareholder_holding GROUP BY instrument_id"),
            "listing":ids("SELECT instrument_id FROM dim_security_listing"),
            "dividends":ids("SELECT instrument_id FROM fact_dividend_event GROUP BY instrument_id"),
            "technical":ids("SELECT instrument_id FROM fact_technical_rating WHERE interval='1D' AND adjust_mode='none' GROUP BY instrument_id"),
            "balance":ids("""SELECT r.instrument_id FROM fact_financial_report r
                JOIN fact_financial_metric v ON r.report_id=v.report_id
                WHERE v.metric_code IN ('total_assets','total_liabilities')
                GROUP BY r.instrument_id HAVING count(DISTINCT v.metric_code)=2"""),
        }
        detailed={}
        for label,sql in {
            "cn":"""SELECT r.instrument_id,count(DISTINCT v.metric_code) n
              FROM fact_financial_report r JOIN fact_financial_metric v USING(report_id)
              WHERE r.source='AKShare:stock_financial_abstract'
              GROUP BY r.instrument_id""",
            "hk":"""SELECT r.instrument_id,count(DISTINCT v.metric_code) n
              FROM fact_financial_report r JOIN fact_financial_metric v USING(report_id)
              WHERE r.source='AKShare:stock_financial_hk_analysis_indicator_em'
              GROUP BY r.instrument_id""",
            "hk_period":"""SELECT r.instrument_id,count(DISTINCT v.metric_code) n
              FROM fact_financial_report r JOIN fact_financial_metric v USING(report_id)
              WHERE r.source='AKShare:stock_financial_hk_analysis_indicator_em_period'
              GROUP BY r.instrument_id""",
        }.items():
            detailed[label]={int(i):int(n) for i,n in db.execute(text(sql)).all()}
        return [dict(r) for r in assets],found,detailed

def relevant(row):
    symbol=row["symbol"]
    market="HK" if symbol.startswith("HKEX:") else "BSE" if symbol.startswith("BSE:") else "CN"
    if row["security_kind"] in ("etf","leveraged","index"):return None
    if not is_company(market,symbol,row["name"]):return None
    return market

def satisfied(row,kind,market,found,detailed):
    iid=int(row["instrument_id"])
    if kind=="financial_metrics":
        return detailed["hk" if market=="HK" else "cn"].get(iid,0)>=10 if market=="HK" else detailed["cn"].get(iid,0)>=14
    if kind=="financial_periods":return detailed["hk_period"].get(iid,0)>=10
    if kind=="valuation_rows":return iid in found["valuation_hk" if market=="HK" else "valuation_cn"]
    if kind=="balance_metrics":return iid in found["balance"]
    key={"profile":"profile","shareholder_rows":"shareholders",
         "listing":"listing","dividends":"dividends","technical":"technical"}.get(kind)
    return iid in found.get(key,set())

def build_task_plan():
    universe,found,detailed=db_coverage()
    markets={"CN":[],"BSE":[],"HK":[]}
    for row in universe:
        market=relevant(row)
        if market:markets[market].append(row)
    for items in markets.values():
        items.sort(key=lambda r:(-float(r["turnover"] or 0),r["symbol"]))
    tasks=[]
    priority=0
    for combination in itertools.zip_longest(markets["CN"],markets["HK"],markets["BSE"]):
        for row in combination:
            if row is None:continue
            market=relevant(row)
            kinds=KINDS_HK if market=="HK" else KINDS_BSE if market=="BSE" else KINDS_CN
            for kind in kinds:
                priority+=1
                tasks.append((row["symbol"],kind,market,priority,
                              "done" if satisfied(row,kind,market,found,detailed) else "pending"))
    return tasks, len(universe), {key:len(val) for key,val in markets.items()}


def seed(con):
    plan, universe_count, eligible = build_task_plan()
    tasks = [task for task in plan if task[-1] == "pending"]
    with con:
        con.executemany("""INSERT OR IGNORE INTO crawl_task
             (symbol,kind,market,priority,status) VALUES (?,?,?,?,?)""",tasks)
    return {"universe":universe_count,"eligible":eligible,
            "missing_tasks_detected":len(tasks),"queue":stats(con)}

def acquire_lock():
    import msvcrt
    handle=LOCK.open("a+b")
    handle.seek(0,os.SEEK_END)
    if handle.tell()==0:handle.write(b"0");handle.flush()
    handle.seek(0)
    try:msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:
        handle.close()
        raise RuntimeError("Another full-market crawler is already active")
    return handle

def action(symbol,kind):
    if kind in ("listing","dividends"):
        from app.modules.fundamentals.coverage import save_listing,save_dividends
        return save_listing(symbol) if kind=="listing" else save_dividends(symbol)
    if kind=="technical":
        from app.modules.technical.compute import calculate_stock
        return calculate_stock(symbol)
    # The existing importer isolates each AKShare call, validates numeric fields,
    # and upserts under PostgreSQL unique constraints.
    return run([symbol],kinds={kind},balance_only=(kind=="balance_metrics"))[symbol].get(kind,0)

def write_log(entry):
    filename=LOGDIR/("full_market_"+datetime.now().strftime("%Y%m%d")+".jsonl")
    with filename.open("a",encoding="utf-8") as f:
        f.write(json.dumps(entry,ensure_ascii=False,default=str)+"\n")

def complete(con,task,result,duration,max_attempts):
    now=utcnow()
    from app.platform.task_queue import classify
    outcome, count, reason = classify(result)
    deferred = outcome == "deferred"
    failed = outcome == "retry"
    success = outcome == "done"
    attempts=int(task["attempts"])+(0 if deferred else 1)
    if success:
        state="done";next_try="";error=None
    elif deferred:
        state="retry";next_try=iso(now+timedelta(minutes=2));error=reason
    elif failed:
        state="blocked" if attempts>=max_attempts else "retry"
        wait=timedelta(days=7) if state=="blocked" else timedelta(minutes=min(240,5*2**min(attempts-1,6)))
        next_try=iso(now+wait)
        error=reason
    else:
        state="empty"  # source did not publish this category for this security
        next_try=iso(now+timedelta(days=14))
        error=None
    con.execute("""UPDATE crawl_task SET status=?,attempts=?,rows_written=rows_written+?,
       next_try_at=?,completed_at=?,last_error=? WHERE symbol=? AND kind=?""",
       (state,attempts,int(result) if success else 0,next_try,iso(now),error,task["symbol"],task["kind"]))
    con.commit()
    entry={"at":iso(now),"symbol":task["symbol"],"market":task["market"],
        "kind":task["kind"],"status":state,"attempt":attempts,
        "rows":int(result) if success else 0,
        "error":error,"elapsed_sec":round(duration,2)}
    write_log(entry)
    return entry

def due_task(con):
    return con.execute("""SELECT * FROM crawl_task WHERE
          (status='pending' OR status='retry' OR status='blocked' OR status='empty')
          AND next_try_at<=? ORDER BY priority ASC LIMIT 1""",(iso(),)).fetchone()

def interruptible_sleep(seconds):
    """React to stop requests while idle or in a source cooldown."""
    until=time.monotonic()+max(0,seconds)
    while not STOP.exists() and time.monotonic()<until:
        time.sleep(min(2,max(0,until-time.monotonic())))

def refresh_due(con, refresh_days):
    cutoff = iso(utcnow()-timedelta(days=refresh_days))
    with con:
        return con.execute("""UPDATE crawl_task SET status='pending',attempts=0,
            next_try_at='' WHERE status='done' AND completed_at<?""", (cutoff,)).rowcount


def run_worker(args):
    VAR.mkdir(parents=True,exist_ok=True)
    locked=acquire_lock()
    con=None
    try:
        STOP.unlink(missing_ok=True)
        con=init()
        refresh_due(con, args.refresh_days)
        seeded=seed(con)
        print("INITIALIZED",json.dumps(seeded,ensure_ascii=False),flush=True)
        snapshot(con,{"pid":os.getpid(),"started_at":iso(),"state":"running",
                      "processed_in_session":0,"current":None})
        errors_in_row=0
        processed=0
        last_external_call=0.0
        last_reseed=time.monotonic()
        while not STOP.exists():
            if args.max_items and processed>=args.max_items:break
            if time.monotonic() - last_reseed >= args.rescan_seconds:
                refresh_due(con, args.refresh_days)
                seeded=seed(con)
                print("RESCAN",json.dumps(seeded,ensure_ascii=False),flush=True)
                last_reseed=time.monotonic()
            task=due_task(con)
            if task is None:
                snapshot(con,{"state":"idle","current":None,"processed_in_session":processed})
                if not args.continuous:break
                interruptible_sleep(30)
                continue
            external=task["kind"]!="technical"
            if external:
                remaining=args.min_interval-(time.monotonic()-last_external_call)
                if remaining>0:interruptible_sleep(remaining)
                if STOP.exists():break
            started=time.monotonic()
            snapshot(con,{"state":"running","current":task["symbol"]+":"+task["kind"],
                          "processed_in_session":processed})
            try:
                result=action(task["symbol"],task["kind"])
            except Exception as e:
                result={"error":type(e).__name__+":"+str(e)[:350]}
            if external:last_external_call=time.monotonic()
            entry=complete(con,task,result,time.monotonic()-started,args.max_attempts)
            processed+=1
            if entry["status"]=="retry" or entry["status"]=="blocked":errors_in_row+=1
            else:errors_in_row=0
            print("RESULT",json.dumps(entry,ensure_ascii=False),flush=True)
            update = {"state":"running","last_result":entry,"processed_in_session":processed}
            if entry["error"]:
                update["last_error"] = entry
            if entry["status"] == "done":
                update["last_success"] = entry
            snapshot(con, update)
            if errors_in_row>=args.circuit_breaker:
                print("SOURCE_COOLDOWN",errors_in_row,flush=True)
                snapshot(con,{"state":"cooldown","processed_in_session":processed})
                interruptible_sleep(args.cooldown_seconds)
                errors_in_row=0
        print("HALTED",json.dumps({"stopped":STOP.exists(),"processed":processed,
                                 "queue":stats(con)},ensure_ascii=False),flush=True)
        snapshot(con,{"state":"stopped","current":None,"processed_in_session":processed})
    finally:
        if con is not None:
            con.close()
        import msvcrt
        locked.seek(0)
        msvcrt.locking(locked.fileno(),msvcrt.LK_UNLCK,1)
        locked.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--status",action="store_true")
    p.add_argument("--stop",action="store_true")
    p.add_argument("--continuous",action="store_true",help="keep running and refresh completed tasks after refresh-days")
    p.add_argument("--max-items",type=int,default=0,help="0 means no total request cap")
    p.add_argument("--min-interval",type=float,default=3.0,help="seconds between external source calls")
    p.add_argument("--max-attempts",type=int,default=4)
    p.add_argument("--refresh-days",type=int,default=30)
    p.add_argument("--rescan-seconds",type=int,default=21600)
    p.add_argument("--circuit-breaker",type=int,default=10)
    p.add_argument("--cooldown-seconds",type=int,default=900)
    args=p.parse_args()
    if args.stop:
        VAR.mkdir(parents=True,exist_ok=True);STOP.touch()
        print("STOP_REQUESTED",str(STOP));return
    if args.status:
        if not STATE.exists():
            print(json.dumps({"state":"not_started"},ensure_ascii=False));return
        con=sqlite3.connect(STATE.resolve().as_uri()+"?mode=ro",uri=True,timeout=5)
        con.row_factory=sqlite3.Row
        try:
            status=json.loads(STATUS.read_text(encoding="utf-8")) if STATUS.exists() else {}
        except (OSError,ValueError):
            status={"state":"unknown"}
        status["tasks"]=stats(con)
        status["ready_tasks"]=con.execute("""SELECT count(*) FROM crawl_task WHERE
        status IN ('pending','retry','blocked','empty') AND next_try_at<=?""",(iso(),)).fetchone()[0]
        print(json.dumps(status,ensure_ascii=False,indent=2),flush=True)
        con.close();return
    if (args.min_interval<1.0 or not 1<=args.max_attempts<=20 or args.refresh_days<1
            or args.cooldown_seconds<30 or args.rescan_seconds<60
            or args.circuit_breaker<1 or args.max_items<0):
        p.error("Unsafe source limits; use min-interval>=1, max-attempts>=1, refresh-days>=1, cooldown>=30")
    # Legacy SQLite worker owns both company and technical kinds.
    with collector_lock(FUNDAMENTALS_PARENT_LOCK) as acquired:
        if not acquired:
            p.error("A PostgreSQL company/technical worker is active")
        run_worker(args)

if __name__=="__main__":main()
