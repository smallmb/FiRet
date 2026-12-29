"""Incremental, limited A/H backfill. Idempotent and safe to rerun; never drops existing rows."""
import argparse
import json
import time
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import select
load_dotenv(Path(__file__).resolve().parents[1]/".env")
from app.core.database import get_session_factory
from app.models.analytics_layers import InstrumentDimension, FinancialReport, DailyValuation
from app.models.business_extensions import CompanyProfile, ShareholderHolding
from app.collectors.company.financials import run

KINDS=("profile","financial_metrics","valuation_rows","shareholder_rows","balance_metrics")

def choose_symbols(market,kind,limit,offset):
    target=InstrumentDimension
    stmt=select(target.symbol).where(
        target.instrument_type=="stock",target.market==market,target.is_active.is_(True)
    )
    id_equals=target.instrument_id
    if kind=="profile":
        stmt=stmt.where(~select(CompanyProfile.instrument_id).where(CompanyProfile.instrument_id==id_equals).exists())
    elif kind=="financial_metrics":
        stmt=stmt.where(~select(FinancialReport.report_id).where(FinancialReport.instrument_id==id_equals,
            FinancialReport.source.like("AKShare:stock_financial%")).exists())
    elif kind=="valuation_rows":
        stmt=stmt.where(~select(DailyValuation.valuation_id).where(DailyValuation.instrument_id==id_equals).exists())
    elif kind=="shareholder_rows":
        stmt=stmt.where(~select(ShareholderHolding.holding_id).where(ShareholderHolding.instrument_id==id_equals).exists())
    elif kind=="balance_metrics":
        stmt=stmt.where(~select(FinancialReport.report_id).where(
            FinancialReport.instrument_id==id_equals,
            FinancialReport.source.like("AKShare:%balance%") if market=="CN"
            else FinancialReport.source.like("AKShare:stock_financial_hk_report_em")
        ).exists())
    with get_session_factory()() as session:
        return session.execute(stmt.order_by(target.symbol).offset(offset).limit(limit)).scalars().all()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--market",choices=["CN","HK"],required=True)
    parser.add_argument("--kind",choices=KINDS,required=True)
    parser.add_argument("--limit",type=int,default=10)
    parser.add_argument("--offset",type=int,default=0)
    parser.add_argument("--pause",type=float,default=1.5)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    if args.market=="HK" and args.kind in ("valuation_rows","shareholder_rows"):
        parser.error("No verified HK source for this category; refusing to populate invented values")
    symbols=choose_symbols(args.market,args.kind,max(1,min(args.limit,50)),max(0,args.offset))
    print(json.dumps({"selected":symbols,"kind":args.kind,"market":args.market},ensure_ascii=False),flush=True)
    if args.dry_run:return
    root=Path(__file__).resolve().parents[1]/"var"/"logs"
    root.mkdir(parents=True,exist_ok=True)
    logfile=root/f"business_{args.market}_{args.kind}_{datetime.now().date().isoformat()}.jsonl"
    with logfile.open("a",encoding="utf-8") as f:
        for symbol in symbols:
            outcome=run([symbol],kinds={args.kind},balance_only=args.kind=="balance_metrics")
            f.write(json.dumps({"symbol":symbol,"outcome":outcome[symbol]},ensure_ascii=False)+"\n")
            f.flush()
            time.sleep(max(0.5,min(args.pause,60)))
    print("LOG_PATH",str(logfile),flush=True)

if __name__=="__main__":main()
