"""Verified non-AI gap collectors: HK valuations, BSE balance sheets, security listings and dividends."""
from __future__ import annotations
import argparse,hashlib,json,re
from datetime import date,datetime,timezone
from decimal import Decimal
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
load_dotenv(Path(__file__).resolve().parents[3]/".env")
from app.platform.database import get_session_factory
from app.adapters.akshare.business import fetch
from app.modules.fundamentals.financials import as_date,decimal,instrument_id,shorten,upsert,save_report,HK_METRICS,currency_code
from app.modules.fundamentals.financial_metadata import unit_for_metric
from app.modules.instruments.instrument_model import InstrumentDimension
from app.modules.fundamentals.models import FinancialReport, FinancialMetricValue, FinancialMetricDefinition, DailyValuation
from app.modules.quotes.models import HKStockDailyBar
from app.modules.instruments.listing_model import SecurityListing
from app.modules.fundamentals.dividend_model import DividendEvent

METRICS={"总市值":"market_cap","市盈率(TTM)":"pe_ttm","市净率":"pb"}
HKD_YI=Decimal("100000000")  # verified 2026-11-04 00700: 36516.06 亿港元 = HKD 3,651,606,000,000

def hk_valuation(symbol,period="近一年",max_rows=900):
    if not symbol.startswith("HKEX:"):raise ValueError("HKEX symbol required")
    with get_session_factory()() as s:
        iid=instrument_id(s,symbol)
        if iid is None:raise ValueError("unknown stock")
        days=set(s.execute(select(HKStockDailyBar.trade_date).where(
            HKStockDailyBar.symbol==symbol,HKStockDailyBar.adjust_mode=="none")).scalars())
    if not days:return {"rows":0,"reason":"no verified daily bars; skip calendar padding"}
    collected={}
    failures={}
    for indicator,field in METRICS.items():
        try: raw=fetch("stock_hk_valuation_baidu",{"symbol":symbol.split(":")[1],
                     "indicator":indicator,"period":period},timeout=55)
        except Exception as e:
            failures[indicator]=type(e).__name__+":"+str(e)[:120]
            continue
        for record in raw:
            day=as_date(record.get("date"))
            value=decimal(record.get("value"))
            if day not in days or value is None:continue
            if field=="market_cap":
                if value<=0 or value>Decimal("100000000"):continue
                value=value*HKD_YI
            elif value<=0 or value>Decimal("100000"):continue
            collected.setdefault(day,{})[field]=value
    if not collected:
        return {"rows":0,"failures":failures,"reason":"no matched trading dates / source data"}
    now=datetime.now(timezone.utc)
    with get_session_factory()() as s,s.begin():
        for day,vals in sorted(collected.items())[-max_rows:]:
            row={
                "instrument_id":iid,"trade_date":day,"currency":"HKD","source":"AKShare",
                "source_api":"stock_hk_valuation_baidu","fetched_at":now,**vals,
            }
            stmt=pg_insert(DailyValuation).values(row)
            stmt=stmt.on_conflict_do_update(index_elements=["instrument_id","trade_date"],
                set_={k:getattr(stmt.excluded,k) for k in row if k not in ("instrument_id","trade_date")})
            s.execute(stmt)
    return {"rows":min(len(collected),max_rows),"failures":failures,
            "metric_fields":sorted({m for values in collected.values() for m in values}),
            "latest":max(collected).isoformat(),"currency":"HKD","market_cap_input_unit":"100million_HKD"}

def bse_balance_bulk(period=date(2026,9,30)):
    if period.month not in (3,6,9,12) or period.day not in (30,31):
        raise ValueError("invalid BSE reporting period")
    raw=fetch("stock_zcfz_bj_em",{"date":period.strftime("%Y%m%d")},timeout=90)
    now=datetime.now(timezone.utc)
    with get_session_factory()() as s,s.begin():
        index=dict(s.execute(select(InstrumentDimension.symbol,InstrumentDimension.instrument_id).where(
            InstrumentDimension.instrument_type=="stock",InstrumentDimension.market=="CN",
            InstrumentDimension.symbol.like("BSE:%"))).all())
        allowed=set(s.execute(select(FinancialMetricDefinition.metric_code)).scalars())
        matched=0;written=0;skipped=0
        for item in raw:
            sym="BSE:"+str(item.get("股票代码","")).strip()
            iid=index.get(sym)
            if not iid:
                skipped+=1;continue
            fields={}
            for source_name,name in (("资产-总资产","total_assets"),
                                     ("负债-总负债","total_liabilities")):
                amount=decimal(item.get(source_name))
                if name in allowed and amount is not None and amount>=0:
                    fields[name]=(amount,source_name)
            if not fields:
                skipped+=1;continue
            rid=save_report(s,iid,period,"CN","AKShare:stock_zcfz_bj_em","CNY")
            disclosed=as_date(item.get("公告日期"))
            if disclosed and disclosed<=date.today():
                s.query(FinancialReport).filter(FinancialReport.report_id==rid).update(
                    {FinancialReport.disclosure_date:disclosed},synchronize_session=False)
            values=[{
                "report_id":rid,"metric_code":name,"metric_value":amount,
                "reported_unit":"currency","reported_currency":"CNY",
                "segment_code":"consolidated","source_label":label,"fetched_at":now
            } for name,(amount,label) in fields.items()]
            written+=upsert(s,FinancialMetricValue,values,["report_id","metric_code","segment_code"])
            matched+=1
    return {"source_rows":len(raw),"matched_stocks":matched,"metric_values_written":written,
            "unmatched_or_empty":skipped,"report_period":str(period)}

def save_listing(symbol):
    hk=symbol.startswith("HKEX:")
    code=symbol.split(":")[1]
    source="stock_hk_security_profile_em" if hk else "stock_profile_cninfo"
    record=fetch(source,{"symbol":code},timeout=45)
    if not record:return 0
    item=record[0]
    if hk:
        data={
            "listing_date":as_date(item.get("上市日期")),
            "isin":shorten(item.get("ISIN（国际证券识别编码）"),20),
            "security_type":shorten(item.get("证券类型"),80),
            "board":shorten(item.get("板块"),80),
            "board_lot":int(x) if (x:=decimal(item.get("每手股数"))) is not None and 0<x<10000000 else None,
        }
    else:
        data={
            "listing_date":as_date(item.get("上市日期")),
            "isin":None,"security_type":"A股",
            "board":shorten(item.get("所属市场"),80),"board_lot":None,
        }
    with get_session_factory()() as s,s.begin():
        iid=instrument_id(s,symbol)
        if iid is None:raise ValueError("stock missing")
        data.update(instrument_id=iid,source_api="AKShare:"+source,fetched_at=datetime.now(timezone.utc))
        return upsert(s,SecurityListing,[data],["instrument_id"])

def hk_cash_value(desc):
    text=(desc or "").replace(" ","").replace(",","")
    match=re.search(r"每股派(?:发)?(港币|港元|人民币|美元)([0-9]+(?:\.[0-9]+)?)元",text)
    if not match:return None,None
    currency={"港币":"HKD","港元":"HKD","人民币":"CNY","美元":"USD"}[match.group(1)]
    value=decimal(match.group(2))
    return value,currency

def save_dividends(symbol,max_events=80):
    hk=symbol.startswith("HKEX:")
    api="stock_hk_dividend_payout_em" if hk else "stock_fhps_detail_em"
    raw=fetch(api,{"symbol":symbol.split(":")[1]},timeout=55)
    items=[]
    for row in raw[-max_events:]:
        if hk:
            plan=shorten(row.get("分红方案"),1200)
            fiscal=shorten(row.get("财政年度"),20)
            period=None # year alone does not establish a company's fiscal year-end date
            announced=as_date(row.get("最新公告日期"))
            ex_date=as_date(row.get("除净日"))
            paid=as_date(row.get("发放日"))
            record_date=None
            cash,currency=hk_cash_value(plan)
            dtype=shorten(row.get("分配类型"),64)
            desc=f"{fiscal or ''}年度 | {plan or ''}"
        else:
            desc=shorten(row.get("现金分红-现金分红比例描述"),1200)
            period=as_date(row.get("报告期"))
            announced=as_date(row.get("最新公告日期")) or as_date(row.get("预案公告日"))
            ex_date=as_date(row.get("除权除息日"))
            record_date=as_date(row.get("股权登记日"))
            paid=None
            val=decimal(row.get("现金分红-现金分红比例"))
            cash=val/Decimal("10") if val is not None and val>=0 else None # A-share payout stated per 10 shares
            currency="CNY"
            dtype=shorten(row.get("方案进度"),64)
        if not desc and cash is None:continue
        identity="|".join(str(x or "") for x in (symbol,period,announced,ex_date,dtype,desc))
        key=hashlib.sha256(identity.encode("utf-8")).hexdigest()
        items.append({
            "event_hash":key,"report_period":period,"announced_on":announced,
            "ex_date":ex_date,"record_date":record_date,"payable_on":paid,
            "distribution_type":dtype,"cash_dividend_per_share":cash,"currency":currency,
            "raw_description":desc,"source_api":"AKShare:"+api,
            "fetched_at":datetime.now(timezone.utc),
        })
    if not items:return 0
    with get_session_factory()() as s,s.begin():
        iid=instrument_id(s,symbol)
        if iid is None:raise ValueError("unknown stock "+symbol)
        for item in items:item["instrument_id"]=iid
        return upsert(s,DividendEvent,items,["instrument_id","event_hash"])

def hk_financial_periods(symbol):
    """Load HK quarterly/interim figures using provider DATE_TYPE_CODE and original currency."""
    if not symbol.startswith("HKEX:"):raise ValueError("HKEX symbol required")
    raw=fetch("stock_financial_hk_analysis_indicator_em",{
        "symbol":symbol.split(":")[1],"indicator":"报告期"},timeout=55)
    types={"001":"annual","002":"interim_ytd","003":"quarter1_ytd","004":"quarter3_ytd"}
    report_rows=0;metric_rows=0
    with get_session_factory()() as s,s.begin():
        iid=instrument_id(s,symbol)
        if iid is None:raise ValueError("unknown stock")
        allowed=set(s.execute(select(FinancialMetricDefinition.metric_code)).scalars())
        for record in raw:
            when=as_date(record.get("REPORT_DATE"))
            dtype=types.get(str(record.get("DATE_TYPE_CODE")))
            if when is None or dtype is None:continue
            values=[]
            currency=currency_code(record.get("CURRENCY"),"HK")
            for raw_field,metric in HK_METRICS.items():
                value=decimal(record.get(raw_field))
                if value is None or metric not in allowed:continue
                unit=unit_for_metric(metric)
                values.append((metric,value,unit,raw_field))
            if not values:continue
            report={
                "instrument_id":iid,"report_period":when,"report_type":dtype,
                "statement_scope":"consolidated","source":"AKShare:stock_financial_hk_analysis_indicator_em",
                "revision_no":1,"currency":currency,"fetched_at":datetime.now(timezone.utc),
            }
            key=("instrument_id","report_period","report_type","statement_scope","source","revision_no")
            stmt=pg_insert(FinancialReport).values(report)
            rid=s.execute(stmt.on_conflict_do_update(index_elements=list(key),
                set_={"currency":stmt.excluded.currency,"fetched_at":stmt.excluded.fetched_at})
                .returning(FinancialReport.report_id)).scalar_one()
            rows=[{
                "report_id":rid,"metric_code":metric,"metric_value":amount,
                "reported_unit":unit,"reported_currency":None if unit=="percent" else currency,
                "segment_code":"consolidated","source_label":label,
                "fetched_at":datetime.now(timezone.utc)
            } for metric,amount,unit,label in values]
            metric_rows+=upsert(s,FinancialMetricValue,rows,["report_id","metric_code","segment_code"])
            report_rows+=1
    return {"reports":report_rows,"metrics":metric_rows}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--task",choices=("hk-valuation","bse-balance","hk-financial-periods","listing","dividends"),required=True)
    parser.add_argument("--symbols",default="HKEX:00700,HKEX:01810,BSE:920000")
    parser.add_argument("--report-date",default="20260930")
    parser.add_argument("--period",default="近一年",choices=("近一年","近三年","全部"))
    args=parser.parse_args()
    if args.task=="bse-balance":
        print(json.dumps(bse_balance_bulk(as_date(args.report_date)),ensure_ascii=False),flush=True)
        return
    for symbol in [x.strip().upper() for x in args.symbols.split(",") if x.strip()]:
        try:
            if args.task=="hk-valuation":result=hk_valuation(symbol,args.period)
            elif args.task=="hk-financial-periods":result=hk_financial_periods(symbol)
            elif args.task=="listing":result=save_listing(symbol)
            else:result=save_dividends(symbol)
            status={"symbol":symbol,"task":args.task,"result":result}
        except Exception as e:status={"symbol":symbol,"task":args.task,"error":type(e).__name__+":"+str(e)[:180]}
        print(json.dumps(status,ensure_ascii=False,default=str),flush=True)
if __name__=="__main__":main()
