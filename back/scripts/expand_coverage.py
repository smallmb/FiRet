"""Bounded, resumable business-data expansion sorted by last stored trading activity.

This module never creates tables or replaces daily bars. Each source call is isolated,
and failures are logged without being treated as successful coverage.
"""
from __future__ import annotations
import argparse
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import select
from app.core.database import get_session_factory
from app.models.analytics_layers import InstrumentDimension, FinancialReport, DailyValuation
from app.models.business_extensions import CompanyProfile, ShareholderHolding
from app.models.market_layers import AStockQuote, HKStockQuote
from app.collectors.company.financials import run

ROOT=Path(__file__).resolve().parents[1]
LOG_DIR=ROOT/"var"/"logs"
KINDS={"profile","financial_metrics","financial_periods","valuation_rows","shareholder_rows"}
HK_NON_COMPANIES=("ETF","基金","杠杆","反向","每日","做多","做空","两倍","两倍看","2倍","倍做","盈富","南方恒生","恒生中国企业","南方东英","期货ETF","交易所买卖基金")

def known_failures(market:str,kind:str)->set[str]:
    path=LOG_DIR/f"expansion_{market}_{kind}.jsonl"
    if not path.exists():return set()
    statuses={}
    for line in path.read_text(encoding="utf-8").splitlines():
        try: row=json.loads(line)
        except ValueError:continue
        statuses[row["symbol"]]=row.get("status")
    return {symbol for symbol,status in statuses.items() if status!="success"}

def is_company(market:str,symbol:str,name:str)->bool:
    if market=="BSE":return bool(re.fullmatch(r"BSE:[0-9]{6}",symbol))
    if market=="CN":return bool(re.fullmatch(r"(SSE|SZSE):[0-9]{6}",symbol))
    if not re.fullmatch(r"HKEX:[0-9]{5}",symbol):return False
    return not any(fragment.lower() in (name or "").lower() for fragment in HK_NON_COMPANIES)

def collect_candidates(market:str,kind:str,limit:int,skip:set[str]):
    quote=HKStockQuote if market=="HK" else AStockQuote
    inst=InstrumentDimension
    stmt=select(inst.symbol,inst.name,quote.turnover).join(quote,quote.symbol==inst.symbol)
    stmt=stmt.where(inst.instrument_type=="stock",inst.is_active.is_(True),inst.market==("CN" if market=="BSE" else market))
    if market=="BSE":stmt=stmt.where(inst.symbol.like("BSE:%"))
    if market=="CN":stmt=stmt.where(~inst.symbol.like("BSE:%"))
    stmt=stmt.where(inst.security_kind.notin_(("etf","leveraged","index")))
    if kind=="profile":
        exists=select(CompanyProfile.instrument_id).where(CompanyProfile.instrument_id==inst.instrument_id).exists()
    elif kind=="financial_periods":
        exists=select(FinancialReport.report_id).where(
            FinancialReport.instrument_id==inst.instrument_id,
            FinancialReport.source=="AKShare:stock_financial_hk_analysis_indicator_em_period",
        ).exists()
    elif kind=="financial_metrics":
        exists=select(FinancialReport.report_id).where(
            FinancialReport.instrument_id==inst.instrument_id,
            FinancialReport.source.like("AKShare:stock_financial%"),
        ).exists()
    elif kind=="valuation_rows":
        exists=select(DailyValuation.valuation_id).where(DailyValuation.instrument_id==inst.instrument_id).exists()
    else:
        exists=select(ShareholderHolding.holding_id).where(ShareholderHolding.instrument_id==inst.instrument_id).exists()
    stmt=stmt.where(~exists).order_by(quote.turnover.desc().nullslast(),inst.symbol.asc())
    selected=[]
    with get_session_factory()() as session:
        for sym,name,turnover in session.execute(stmt).all():
            if sym in skip or not is_company(market,sym,name):continue
            selected.append({"symbol":sym,"name":name,"turnover":str(turnover) if turnover is not None else None})
            if len(selected)>=limit:break
    return selected

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--market",choices=("CN","HK","BSE"),required=True)
    parser.add_argument("--kind",choices=tuple(sorted(KINDS)),required=True)
    parser.add_argument("--limit",type=int,default=12)
    parser.add_argument("--pause",type=float,default=1.5)
    parser.add_argument("--max-failures",type=int,default=4)
    parser.add_argument("--dry-run",action="store_true")
    parser.add_argument("--retry-failed",action="store_true")
    args=parser.parse_args()
    if args.market=="HK" and args.kind=="shareholder_rows":
        parser.error("HK major shareholders need verified filing data; no fabricated imports.")
    if args.kind=="financial_periods" and args.market!="HK":
        parser.error("financial_periods is only available for HK")
    LOG_DIR.mkdir(parents=True,exist_ok=True)
    skip=set() if args.retry_failed else known_failures(args.market,args.kind)
    selected=collect_candidates(args.market,args.kind,max(1,min(args.limit,40)),skip)
    print("BATCH",json.dumps({"market":args.market,"kind":args.kind,"selected":selected,"excluded_previous_failures":len(skip)},ensure_ascii=False),flush=True)
    if args.dry_run:return
    logfile=LOG_DIR/f"expansion_{args.market}_{args.kind}.jsonl"
    counts={"success":0,"failed":0,"empty":0,"attempted":0}
    with logfile.open("a",encoding="utf-8") as output:
        for item in selected:
            start=time.monotonic()
            result=run([item["symbol"]],kinds={args.kind})[item["symbol"]][args.kind]
            if isinstance(result,int) and result>0:status="success"
            elif isinstance(result,dict):status="failed"
            else:status="empty"
            record={
                "timestamp":datetime.now(timezone.utc).isoformat(),
                "market":args.market,"kind":args.kind,"symbol":item["symbol"],
                "name":item["name"],"status":status,
                "source_result":result,"elapsed_seconds":round(time.monotonic()-start,2),
            }
            output.write(json.dumps(record,ensure_ascii=False,default=str)+"\n")
            output.flush()
            counts[status]+=1;counts["attempted"]+=1
            print("PROGRESS",json.dumps({"symbol":item["symbol"],"status":status,"result":result,"counts":counts},ensure_ascii=False),flush=True)
            if counts["failed"]>=max(1,args.max_failures):
                print("STOP_TOO_MANY_FAILURES",flush=True);break
            time.sleep(max(0.5,min(10,args.pause)))
    print("SUMMARY",json.dumps({"market":args.market,"kind":args.kind,"counts":counts,"logfile":str(logfile)},ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
