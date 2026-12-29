"""Bulk A-share income statement and operating cashflow by declared report date.

AKShare source units are CNY and values are year-to-date for interim/quarter reports.
Read each public-source report once, apply only validated mapped fields, keep
report-date, disclosure-date and source provenance. Never touch historical bars.
"""
from __future__ import annotations
import argparse,json
from datetime import date,datetime,timezone
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
load_dotenv(Path(__file__).resolve().parents[1]/".env")
from app.core.database import get_session_factory
from app.integrations.akshare.business import fetch
from app.collectors.company.financials import as_date,decimal,report_type
from app.models.analytics_layers import (
    InstrumentDimension,FinancialReport,FinancialMetricValue,FinancialMetricDefinition
)

REPORTS={
    "income":("stock_lrb_em",{"营业总收入":"revenue","净利润":"net_profit"}),
    "cashflow":("stock_xjll_em",{"经营性现金流-现金流量净额":"operating_cash_flow"}),
}
def collect(report_date:date,kind:str,max_stocks=6000,batch_size=175,dry_run=False):
    if report_date>date.today():raise ValueError("report period cannot be in the future")
    api,fields=REPORTS[kind]
    source_records=fetch(api,{"date":report_date.strftime("%Y%m%d")},timeout=150)
    with get_session_factory()() as s:
        ids={symbol.split(":")[1]:(symbol,iid) for symbol,iid in s.execute(
            select(InstrumentDimension.symbol,InstrumentDimension.instrument_id).where(
                InstrumentDimension.instrument_type=="stock",
                InstrumentDimension.market=="CN",
                InstrumentDimension.symbol.not_like("BSE:%"))).all()}
        definitions=set(s.execute(select(FinancialMetricDefinition.metric_code)).scalars())
    rows=[]
    skipped={"no_instrument":0,"no_valid_metrics":0,"duplicate_source_code":0}
    seen=set()
    for rec in source_records:
        code=str(rec.get("股票代码") or "").strip().zfill(6)
        if code not in ids:
            skipped["no_instrument"]+=1;continue
        symbol,iid=ids[code]
        if iid in seen:
            skipped["duplicate_source_code"]+=1;continue
        seen.add(iid)
        values=[]
        for raw_key,metric in fields.items():
            if metric not in definitions:continue
            value=decimal(rec.get(raw_key))
            if value is not None:
                values.append({"metric_code":metric,"metric_value":value,"reported_unit":"currency",
                               "reported_currency":"CNY","segment_code":"consolidated",
                               "source_label":raw_key,"fetched_at":datetime.now(timezone.utc)})
        if not values:
            skipped["no_valid_metrics"]+=1;continue
        disclosure=as_date(rec.get("公告日期"))
        if disclosure and disclosure>date.today():disclosure=None
        rows.append({"iid":iid,"symbol":symbol,"disclosure_date":disclosure,"values":values})
        if len(rows)>=max_stocks:break
    if dry_run:
        return {"api":api,"source_count":len(source_records),"matched":len(rows),
                "sample":[{"symbol":r["symbol"],"metrics":[v["metric_code"] for v in r["values"]],
                           "values":[str(v["metric_value"]) for v in r["values"]]} for r in rows[:4]],
                "skipped":skipped,"dry_run":True}
    totals={"reports":0,"metric_values":0,"completed_batches":0,"failed_batches":[]}
    for offset in range(0,len(rows),batch_size):
        chunk=rows[offset:offset+batch_size]
        now=datetime.now(timezone.utc)
        reports=[{
            "instrument_id":r["iid"],"report_period":report_date,
            "report_type":report_type(report_date,"CN"),"statement_scope":"consolidated",
            "revision_no":1,"source":"AKShare:"+api,
            "currency":"CNY","disclosure_date":r["disclosure_date"],"fetched_at":now
        } for r in chunk]
        key=("instrument_id","report_period","report_type","statement_scope","source","revision_no")
        try:
            with get_session_factory()() as s,s.begin():
                stmt=pg_insert(FinancialReport).values(reports)
                existing=s.execute(stmt.on_conflict_do_update(
                    index_elements=list(key),
                    set_={"fetched_at":stmt.excluded.fetched_at,
                          "disclosure_date":stmt.excluded.disclosure_date,
                          "currency":stmt.excluded.currency})
                    .returning(FinancialReport.instrument_id,FinancialReport.report_id)).all()
                rid_map={iid:rid for iid,rid in existing}
                all_metrics=[]
                for rec in chunk:
                    for val in rec["values"]:
                        all_metrics.append({"report_id":rid_map[rec["iid"]],**val})
                if all_metrics:
                    stmt2=pg_insert(FinancialMetricValue).values(all_metrics)
                    s.execute(stmt2.on_conflict_do_update(
                        index_elements=["report_id","metric_code","segment_code"],
                        set_={"metric_value":stmt2.excluded.metric_value,
                              "reported_unit":stmt2.excluded.reported_unit,
                              "reported_currency":stmt2.excluded.reported_currency,
                              "source_label":stmt2.excluded.source_label,
                              "fetched_at":stmt2.excluded.fetched_at}))
            totals["reports"]+=len(reports)
            totals["metric_values"]+=len(all_metrics)
            totals["completed_batches"]+=1
            print("PROGRESS",json.dumps({"kind":kind,"offset":offset,
                "batch_reports":len(reports),"cumulative":totals["reports"]}),flush=True)
        except Exception as e:
            totals["failed_batches"].append({"offset":offset,"error":type(e).__name__+":"+str(e)[:140]})
            print("FAILED_BATCH",totals["failed_batches"][-1],flush=True)
            if len(totals["failed_batches"])>=3:break
    return {"report_period":str(report_date),"kind":kind,"source":api,
            "source_count":len(source_records),"matched":len(rows),"skipped":skipped,**totals}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--report-date",required=True,help="YYYYMMDD")
    parser.add_argument("--kind",choices=("income","cashflow","both"),default="both")
    parser.add_argument("--max-stocks",type=int,default=5500)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    period=as_date(args.report_date)
    if period is None or period.month not in (3,6,9,12):
        parser.error("invalid quarter end date")
    for kind in ("income","cashflow") if args.kind=="both" else (args.kind,):
        try:result=collect(period,kind,max_stocks=max(1,min(args.max_stocks,6000)),dry_run=args.dry_run)
        except Exception as error:result={"error":type(error).__name__+":"+str(error)[:250]}
        print("RESULT",json.dumps({"kind":kind,"result":result},ensure_ascii=False,default=str),flush=True)
if __name__=="__main__":main()
