"""Batch technical ratings for stocks with saved historical OHLCV; no AKShare requests."""
from __future__ import annotations
import argparse
import json
import time
from datetime import datetime,timezone
from pathlib import Path
from sqlalchemy import select
from app.core.database import get_session_factory
from app.models.analytics_layers import InstrumentDimension
from app.models.business_extensions import TechnicalRating
from app.models.market_layers import AStockQuote,HKStockQuote
from app.services.technical_service import evaluate
from scripts.expand_coverage import is_company

LOG_DIR=Path(__file__).resolve().parents[1]/"var"/"logs"

def candidates(market,limit,skip):
    inst=InstrumentDimension
    quote=HKStockQuote if market=="HK" else AStockQuote
    rated=select(TechnicalRating.rating_id).where(
        TechnicalRating.instrument_id==inst.instrument_id,
        TechnicalRating.interval=="1D",TechnicalRating.adjust_mode=="none").exists()
    stmt=select(inst.symbol,inst.name).join(quote,quote.symbol==inst.symbol).where(
        inst.instrument_type=="stock",inst.market=="HK" if market=="HK" else inst.market=="CN",
        inst.is_active.is_(True),~rated,
        inst.symbol.like("BSE:%") if market=="BSE" else inst.symbol.not_like("BSE:%"),
    ).order_by(quote.turnover.desc().nullslast(),inst.symbol)
    result=[]
    with get_session_factory()() as session:
        for symbol,name in session.execute(stmt).all():
            if symbol in skip or (market!="BSE" and not is_company(market,symbol,name)):continue
            result.append({"symbol":symbol,"name":name})
            if len(result)>=limit:break
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--market",choices=["CN","HK","BSE"],required=True)
    p.add_argument("--limit",type=int,default=30)
    p.add_argument("--intervals",default="1D,1W,1M")
    p.add_argument("--dry-run",action="store_true")
    p.add_argument("--retry-failed",action="store_true")
    args=p.parse_args()
    log=LOG_DIR/f"technical_expansion_{args.market}.jsonl"
    LOG_DIR.mkdir(parents=True,exist_ok=True)
    failed=set()
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            try:
                entry=json.loads(line)
                if entry["status"]!="success":failed.add(entry["symbol"])
                else:failed.discard(entry["symbol"])
            except (KeyError,ValueError):pass
    intervals=[s.strip() for s in args.intervals.split(",")]
    if not intervals or any(s not in ("1D","1W","1M","1Y") for s in intervals):
        p.error("invalid --intervals; quote the value in PowerShell or omit for default 1D,1W,1M")
    chosen=candidates(args.market,max(1,min(args.limit,250)),set() if args.retry_failed else failed)
    print("BATCH",json.dumps({"market":args.market,"count":len(chosen),"selected":chosen},ensure_ascii=False),flush=True)
    if args.dry_run:return
    counts={"success":0,"incomplete":0,"failed":0}
    with log.open("a",encoding="utf-8") as out:
        for item in chosen:
            details={}
            for period in intervals:
                try:details[period]=evaluate(item["symbol"],period)
                except Exception as err:details[period]={"status":"error","error":type(err).__name__+":"+str(err)[:160]}
            good=any(v.get("status")=="success" for v in details.values())
            has_error=any(v.get("status")=="error" for v in details.values())
            status="failed" if has_error else "success" if good else "incomplete"
            counts[status]+=1
            row={"symbol":item["symbol"],"name":item["name"],"status":status,
                 "timestamp":datetime.now(timezone.utc).isoformat(),"intervals":details}
            out.write(json.dumps(row,ensure_ascii=False,default=str)+"\n");out.flush()
            print("PROGRESS",json.dumps({"symbol":item["symbol"],"status":status,
                  "intervals":{k:v.get("status") for k,v in details.items()},"counts":counts},ensure_ascii=False),flush=True)
    print("SUMMARY",json.dumps({"market":args.market,"counts":counts,"log":str(log)},ensure_ascii=False),flush=True)

if __name__=="__main__":main()
