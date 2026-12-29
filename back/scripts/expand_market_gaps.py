"""Safety-bounded BSE and Hong Kong backfill; skips existing records and logs failures."""
from __future__ import annotations
import argparse,json,time
from datetime import datetime,timezone
from pathlib import Path
from sqlalchemy import select
from app.core.database import get_session_factory
from app.models.analytics_layers import InstrumentDimension,FinancialReport,DailyValuation
from app.models.business_extensions import CompanyProfile,ShareholderHolding
from app.models.market_data_extras import SecurityListing,DividendEvent
from app.models.market_layers import AStockQuote,HKStockQuote
from app.collectors.company.financials import run
from app.collectors.company.coverage import hk_valuation,save_dividends,save_listing,hk_financial_periods
from scripts.expand_coverage import is_company

LOG_DIR=Path(__file__).resolve().parents[1]/"var"/"logs"
KINDS=("profile","financial_metrics","financial_periods","valuation_rows","shareholder_rows",
       "balance_metrics","listing","dividends")

def previous_failures(path):
    seen={}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row=json.loads(line)
                seen[row["symbol"]]=row["status"]
            except (ValueError,KeyError):pass
    return {s for s,v in seen.items() if v!="success"}

def eligible(market,kind,limit,skip):
    inst=InstrumentDimension
    quote=HKStockQuote if market=="HK" else AStockQuote
    if market=="BSE":match=inst.symbol.like("BSE:%")
    elif market=="HK":match=inst.symbol.like("HKEX:%")
    else:match=inst.symbol.like("SSE:%")|inst.symbol.like("SZSE:%")
    query=select(inst.symbol,inst.name).outerjoin(quote,quote.symbol==inst.symbol).where(
        inst.market=="HK" if market=="HK" else inst.market=="CN",
        inst.instrument_type=="stock",inst.is_active.is_(True),match
    )
    iid=inst.instrument_id
    if kind=="profile":
        exists=select(CompanyProfile.instrument_id).where(CompanyProfile.instrument_id==iid).exists()
    elif kind=="financial_metrics":
        api="stock_financial_hk_analysis_indicator_em" if market=="HK" else "stock_financial_abstract"
        exists=select(FinancialReport.report_id).where(
            FinancialReport.instrument_id==iid,FinancialReport.source=="AKShare:"+api).exists()
    elif kind=="financial_periods":
        exists=select(FinancialReport.report_id).where(
            FinancialReport.instrument_id==iid,
            FinancialReport.source=="AKShare:stock_financial_hk_analysis_indicator_em",
            FinancialReport.report_type.in_(("interim_ytd","quarter1_ytd","quarter3_ytd"))).exists()
    elif kind=="balance_metrics":
        api="stock_financial_hk_report_em" if market=="HK" else "stock_balance_sheet_by_report_em"
        exists=select(FinancialReport.report_id).where(
            FinancialReport.instrument_id==iid,FinancialReport.source=="AKShare:"+api).exists()
    elif kind=="valuation_rows":
        exists=select(DailyValuation.valuation_id).where(
            DailyValuation.instrument_id==iid).exists()
    elif kind=="shareholder_rows":
        exists=select(ShareholderHolding.holding_id).where(
            ShareholderHolding.instrument_id==iid).exists()
    elif kind=="listing":
        exists=select(SecurityListing.instrument_id).where(
            SecurityListing.instrument_id==iid).exists()
    else:
        exists=select(DividendEvent.event_id).where(
            DividendEvent.instrument_id==iid).exists()
    query=query.where(~exists).order_by(quote.turnover.desc().nullslast(),inst.symbol)
    selected=[]
    with get_session_factory()() as s:
        for symbol,name in s.execute(query).all():
            if symbol in skip:continue
            if market=="HK" and not is_company("HK",symbol,name):continue
            selected.append({"symbol":symbol,"name":name})
            if len(selected)>=limit:break
    return selected

def task(symbol,market,kind,period):
    if kind=="valuation_rows" and market=="HK":return hk_valuation(symbol,period)
    if kind=="financial_periods" and market=="HK":return hk_financial_periods(symbol)
    if kind=="listing":return save_listing(symbol)
    if kind=="dividends":return save_dividends(symbol)
    response=run([symbol],kinds={kind},balance_only=(kind=="balance_metrics"))
    return response[symbol][kind]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--market",required=True,choices=("BSE","CN","HK"))
    p.add_argument("--kind",required=True,choices=KINDS)
    p.add_argument("--limit",type=int,default=10)
    p.add_argument("--pause",type=float,default=1.5)
    p.add_argument("--max-failures",type=int,default=4)
    p.add_argument("--period",choices=("近一年","近三年"),default="近一年")
    p.add_argument("--dry-run",action="store_true")
    p.add_argument("--retry-failed",action="store_true")
    args=p.parse_args()
    if args.kind=="financial_periods" and args.market!="HK":
        p.error("financial_periods only applies to HK companies")
    if args.market=="HK" and args.kind in ("shareholder_rows",):
        p.error("No verified HK top-holder source. Preserve missing data instead of fabricating shareholders.")
    if args.market=="CN" and args.kind=="balance_metrics":
        pass
    LOG_DIR.mkdir(parents=True,exist_ok=True)
    path=LOG_DIR/f"gap_{args.market}_{args.kind}.jsonl"
    skip=set() if args.retry_failed else previous_failures(path)
    batch=eligible(args.market,args.kind,max(1,min(args.limit,35)),skip)
    print("BATCH",json.dumps({"market":args.market,"kind":args.kind,
        "selected":batch,"excluded_failures":len(skip)},ensure_ascii=False),flush=True)
    if args.dry_run:return
    stats={"success":0,"failed":0,"empty":0}
    with path.open("a",encoding="utf-8") as out:
        for item in batch:
            start=time.monotonic()
            try:
                result=task(item["symbol"],args.market,args.kind,args.period)
                if isinstance(result,dict):
                    status="success" if result.get("rows",0)>0 or result.get("metrics",0)>0 else "failed" if result.get("failures") else "empty"
                elif isinstance(result,int):
                    status="success" if result>0 else "empty"
                else:status="empty"
            except Exception as e:
                status="failed";result={"error":type(e).__name__+":"+str(e)[:200]}
            stats[status]+=1
            record={"timestamp":datetime.now(timezone.utc).isoformat(),
                    "market":args.market,"kind":args.kind,**item,"status":status,
                    "result":result,"seconds":round(time.monotonic()-start,2)}
            out.write(json.dumps(record,ensure_ascii=False,default=str)+"\n");out.flush()
            print("PROGRESS",json.dumps(record,ensure_ascii=False,default=str),flush=True)
            if stats["failed"]>=max(1,args.max_failures):
                print("STOP_ERROR_THRESHOLD",flush=True);break
            time.sleep(max(0.5,min(10,args.pause)))
    print("SUMMARY",json.dumps({"market":args.market,"kind":args.kind,"stats":stats,
        "log":str(path)},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
