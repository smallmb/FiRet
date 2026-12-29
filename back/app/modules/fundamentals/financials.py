"""Import verified A/H company profiles, financial metrics, valuations and major shareholders."""
from __future__ import annotations
import argparse
import json
import logging
import math
import sys
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")
from app.platform.database import get_session_factory
from app.modules.instruments.instrument_model import InstrumentDimension
from app.modules.fundamentals.models import FinancialReport, FinancialMetricDefinition, FinancialMetricValue, DailyValuation
from app.modules.fundamentals.extensions import CompanyProfile, ShareholderHolding
from app.adapters.akshare.business import fetch
from app.modules.fundamentals.financial_metadata import A_EXTRA_METRICS, HK_EXTRA_METRICS, unit_for_metric

LOG = logging.getLogger("business_sync")

def decimal(value):
    if value is None or isinstance(value,bool):
        return None
    s=str(value).replace(",","").strip()
    if not s or s.lower() in ("nan","none","null","--","-"):
        return None
    factor=Decimal(1)
    if s.endswith("%"):
        s=s[:-1]
    if s.endswith("万亿"):
        factor=Decimal("1000000000000");s=s[:-2]
    elif s.endswith("亿"):
        factor=Decimal("100000000");s=s[:-1]
    elif s.endswith("万"):
        factor=Decimal("10000");s=s[:-1]
    try:
        number=Decimal(s)*factor
        return number if number.is_finite() else None
    except InvalidOperation:
        return None

def as_date(s):
    if not s:return None
    try:
        s=str(s)[:10].replace("/","-")
        if len(s)==8 and s.isdigit():
            return date(int(s[:4]),int(s[4:6]),int(s[6:8]))
        return date.fromisoformat(s)
    except (ValueError,TypeError):return None

def as_int(n):
    d=decimal(n)
    return int(d) if d is not None and d>=0 and d<1000000000 else None

def shorten(value,n=500):
    return str(value).strip()[:n] if value is not None and str(value).strip() else None

def instrument_id(session,symbol):
    return session.execute(select(InstrumentDimension.instrument_id).where(
        InstrumentDimension.symbol==symbol,
        InstrumentDimension.instrument_type=="stock",
    )).scalar_one_or_none()

def upsert(session, model, rows, key, update=None):
    """Deduplicate and cap parameter count; preserve fields absent from partial rows."""
    unique = {}
    for row in rows:
        identity = tuple(row[k] for k in key)
        if identity in unique:
            unique[identity].update(row)
        else:
            unique[identity] = dict(row)
    groups = {}
    for row in unique.values():
        groups.setdefault(tuple(sorted(row)), []).append(row)
    total = 0
    for fields, group in groups.items():
        cols = [c for c in (update if update is not None else fields) if c in fields and c not in key]
        for offset in range(0, len(group), 500):
            stmt = pg_insert(model).values(group[offset:offset+500])
            if cols:
                stmt = stmt.on_conflict_do_update(index_elements=[getattr(model,k) for k in key],
                    set_={c:getattr(stmt.excluded,c) for c in cols})
            else:
                stmt = stmt.on_conflict_do_nothing(index_elements=[getattr(model,k) for k in key])
            result = session.execute(stmt.returning(getattr(model,key[0])))
            total += len(result.fetchall())
    return total


def currency_code(raw,market):
    x=str(raw or "").strip().upper()
    for candidates,code in [
        (("人民币","RMB","CNY"),"CNY"),(("港元","港币","HKD"),"HKD"),
        (("美元","USD"),"USD"),
    ]:
        if any(k in x for k in candidates):return code
    return "CNY" if market=="CN" else None

def save_profile(symbol, market):
    api="stock_profile_cninfo" if market=="CN" else "stock_hk_company_profile_em"
    code=symbol.split(":")[1]
    results=fetch(api,{"symbol":code})
    if not results:return 0
    item=results[0]
    if market=="CN":
        row={
            "legal_name":shorten(item.get("公司名称"),300),
            "english_name":shorten(item.get("英文名称"),300),
            "website":shorten(item.get("官方网站"),2048),
            "founded_on":as_date(item.get("成立日期")),
            "headquarters":shorten(item.get("办公地址") or item.get("注册地址"),500),
            "industry":shorten(item.get("所属行业"),160),
            "employee_count":as_int(item.get("员工人数")),
            "description":shorten(item.get("经营范围") or item.get("主营业务"),2500),
        }
    else:
        row={
            "legal_name":shorten(item.get("公司名称"),300),
            "english_name":shorten(item.get("英文名称"),300),
            "website":shorten(item.get("公司网址"),2048),
            "founded_on":as_date(item.get("公司成立日期")),
            "headquarters":shorten(item.get("办公地址"),500),
            "industry":shorten(item.get("所属行业"),160),
            "employee_count":as_int(item.get("员工人数")),
            "description":shorten(item.get("公司介绍"),2500),
        }
    if not row.get("legal_name"):
        return 0
    with get_session_factory()() as s,s.begin():
        iid=instrument_id(s,symbol)
        if iid is None:raise ValueError("unknown stock "+symbol)
        row.update(instrument_id=iid,source_api="AKShare:"+api,fetched_at=datetime.now(timezone.utc))
        count=upsert(s,CompanyProfile,[row],["instrument_id"])
        s.execute(update(InstrumentDimension).where(
            InstrumentDimension.instrument_id==iid,
            InstrumentDimension.security_kind=="unknown",
        ).values(security_kind="company"))
        return count

A_METRICS={
    ("常用指标","营业总收入"):"revenue",
    ("常用指标","净利润"):"net_profit",
    ("常用指标","归母净利润"):"net_profit_parent",
    ("常用指标","经营现金流量净额"):"operating_cash_flow",
    ("常用指标","基本每股收益"):"eps_basic",
    ("每股指标","稀释每股收益"):"eps_diluted",
    ("常用指标","净资产收益率(ROE)"):"roe",
}
HK_METRICS={
    "OPERATE_INCOME":"revenue",
    "HOLDER_PROFIT":"net_profit_parent",
    "BASIC_EPS":"eps_basic",
    "DILUTED_EPS":"eps_diluted",
    "ROE_AVG":"roe",
}

A_METRICS.update(A_EXTRA_METRICS)
HK_METRICS.update(HK_EXTRA_METRICS)

def report_type(period,market):
    if market=="HK":return "annual"
    if period.month==12:return "annual_ytd"
    if period.month==6:return "interim_ytd"
    return "quarter_ytd"

def save_report(s,iid,period,market,source,currency):
    record={
        "instrument_id":iid,"report_period":period,"report_type":report_type(period,market),
        "statement_scope":"consolidated","revision_no":1,"source":source,
        "currency":currency,"fetched_at":datetime.now(timezone.utc),
    }
    stmt=pg_insert(FinancialReport).values(record)
    unique=["instrument_id","report_period","report_type","statement_scope","source","revision_no"]
    stmt=stmt.on_conflict_do_update(index_elements=[getattr(FinancialReport,k) for k in unique],
        set_={"fetched_at":stmt.excluded.fetched_at,"currency":stmt.excluded.currency})
    return s.execute(stmt.returning(FinancialReport.report_id)).scalar_one()

def save_financial(symbol,market,max_reports=8):
    code=symbol.split(":")[1]
    if market=="CN":
        api="stock_financial_abstract"
        raw=fetch(api,{"symbol":code})
        data={}
        for row in raw:
            metric=A_METRICS.get((row.get("选项"),row.get("指标")))
            if metric is None:continue
            for key,val in row.items():
                period=as_date(key)
                if period is None:continue
                amount=decimal(val)
                if amount is None:continue
                data.setdefault(period,{})[metric]=(amount,row.get("指标"))
        currency_by_period={period:"CNY" for period in data}
    else:
        api="stock_financial_hk_analysis_indicator_em"
        raw=fetch(api,{"symbol":code,"indicator":"年度"})
        data={}
        currency_by_period={}
        for row in raw:
            period=as_date(row.get("REPORT_DATE"))
            if not period:continue
            values={}
            for field,metric in HK_METRICS.items():
                amount=decimal(row.get(field))
                if amount is not None:values[metric]=(amount,field)
            if values:data[period]=values
            currency_by_period[period]=currency_code(row.get("CURRENCY"),market)
    if not data:return 0
    source="AKShare:"+api
    count=0
    periods=sorted(data,reverse=True)[:max_reports]
    with get_session_factory()() as s,s.begin():
        iid=instrument_id(s,symbol)
        if iid is None:raise ValueError("unknown stock "+symbol)
        definitions=set(s.execute(select(FinancialMetricDefinition.metric_code)).scalars())
        for period in periods:
            available={k:v for k,v in data[period].items() if k in definitions}
            if not available:continue
            currency=currency_by_period.get(period)
            rid=save_report(s,iid,period,market,source,currency)
            values=[]
            for metric,(amount,label) in available.items():
                unit=unit_for_metric(metric)
                values.append({
                    "report_id":rid,"metric_code":metric,"metric_value":amount,"reported_unit":unit,
                    "reported_currency":None if unit=="percent" else currency,"segment_code":"consolidated",
                    "source_label":shorten(label,120),"fetched_at":datetime.now(timezone.utc),
                })
            count+=upsert(s,FinancialMetricValue,values,["report_id","metric_code","segment_code"])
    return count

def save_hk_reporting_periods(symbol, max_reports=12):
    """Quarterly/interim HK financial indicators, with correct fiscal-year-to-date labels."""
    if not symbol.startswith("HKEX:"):
        return 0
    api="stock_financial_hk_analysis_indicator_em"
    items=fetch(api,{"symbol":symbol.split(":")[1],"indicator":"报告期"},timeout=75)
    grouped={}
    types={}
    currencies={}
    for item in items:
        d=as_date(item.get("REPORT_DATE"))
        if d is None:continue
        period_kind=str(item.get("DATE_TYPE_CODE") or "").zfill(3)
        report_kind={"001":"annual","002":"interim_ytd","003":"quarter_ytd","004":"quarter_ytd"}.get(period_kind)
        if report_kind is None:continue
        selected={}
        for field,metric in HK_METRICS.items():
            val=decimal(item.get(field))
            if val is not None:selected[metric]=(val,field)
        if not selected:continue
        grouped[d]=selected
        types[d]=report_kind
        currencies[d]=currency_code(item.get("CURRENCY"),"HK")
    count=0
    source="AKShare:stock_financial_hk_analysis_indicator_em_period"
    with get_session_factory()() as s,s.begin():
        iid=instrument_id(s,symbol)
        if iid is None:raise ValueError("unknown "+symbol)
        defined=set(s.execute(select(FinancialMetricDefinition.metric_code)).scalars())
        for d in sorted(grouped,reverse=True)[:max_reports]:
            values={k:v for k,v in grouped[d].items() if k in defined}
            if not values:continue
            currency=currencies.get(d)
            row={
                "instrument_id":iid,"report_period":d,
                "report_type":types[d],"statement_scope":"consolidated",
                "revision_no":1,"source":source,"currency":currency,
                "fetched_at":datetime.now(timezone.utc),
            }
            stmt=pg_insert(FinancialReport).values(row)
            keys=("instrument_id","report_period","report_type","statement_scope","source","revision_no")
            stmt=stmt.on_conflict_do_update(index_elements=keys,
                set_={"currency":stmt.excluded.currency,"fetched_at":stmt.excluded.fetched_at})
            rid=s.execute(stmt.returning(FinancialReport.report_id)).scalar_one()
            metric_rows=[]
            for metric,(value,label) in values.items():
                unit=unit_for_metric(metric)
                metric_rows.append({
                    "report_id":rid,"metric_code":metric,"metric_value":value,
                    "reported_unit":unit,"reported_currency":None if unit=="percent" else currency,
                    "segment_code":"consolidated","source_label":label,
                    "fetched_at":datetime.now(timezone.utc),
                })
            count+=upsert(s,FinancialMetricValue,metric_rows,
                ["report_id","metric_code","segment_code"])
    return count


def save_valuation(symbol,market,max_days=1500):
    if market=="HK":
        # Reuse the verified Hong Kong market-cap/PE/PB importer; only exchange trading dates.
        from app.modules.fundamentals.coverage import hk_valuation
        outcome=hk_valuation(symbol,period="近一年",max_rows=min(max_days,300))
        return outcome.get("rows",0)
    api="stock_value_em"
    raw=fetch(api,{"symbol":symbol.split(":")[1]})
    records=[]
    for row in raw[-max_days:]:
        trade_date=as_date(row.get("数据日期"))
        if not trade_date:continue
        vals={
            "market_cap":decimal(row.get("总市值")),
            "float_market_cap":decimal(row.get("流通市值")),
            "total_shares":decimal(row.get("总股本")),
            "float_shares":decimal(row.get("流通股本")),
            "pe_ttm":decimal(row.get("PE(TTM)")),
            "pb":decimal(row.get("市净率")),
            "ps_ttm":decimal(row.get("市销率")),
        }
        if all(v is None for v in vals.values()):continue
        records.append({
            "trade_date":trade_date,**vals,"currency":"CNY","source":"AKShare",
            "source_api":api,"fetched_at":datetime.now(timezone.utc),
        })
    if not records:return 0
    with get_session_factory()() as s,s.begin():
        iid=instrument_id(s,symbol)
        if iid is None:raise ValueError("unknown stock "+symbol)
        for row in records:row["instrument_id"]=iid
        # Large chunks avoid PostgreSQL bind parameter limits.
        total=0
        for start in range(0,len(records),250):
            total+=upsert(s,DailyValuation,records[start:start+250],["instrument_id","trade_date"])
    return total

def save_shareholders(symbol,market,period=None):
    if market!="CN":return 0
    if period is None:
        today=date.today()
        quarter=(today.month-1)//3
        year=today.year if quarter else today.year-1
        month=quarter*3 if quarter else 12
        import calendar
        period=date(year,month,calendar.monthrange(year,month)[1])
    api="stock_gdfx_top_10_em"
    prefix={"SSE":"sh","SZSE":"sz","BSE":"bj"}.get(symbol.split(":")[0])
    if not prefix:return 0
    raw=fetch(api,{"symbol":prefix+symbol.split(":")[1],"date":period.strftime("%Y%m%d")})
    rows=[]
    for row in raw:
        holder=shorten(row.get("股东名称"),300)
        if not holder:continue
        rows.append({
            "report_date":period,"holder_name":holder,
            "shares":decimal(row.get("持股数")),
            "holding_percent":decimal(row.get("占总股本持股比例")),
            "source_api":"AKShare:"+api,"fetched_at":datetime.now(timezone.utc),
        })
    with get_session_factory()() as s,s.begin():
        iid=instrument_id(s,symbol)
        if iid is None:raise ValueError("unknown stock "+symbol)
        for row in rows:row["instrument_id"]=iid
        return upsert(s,ShareholderHolding,rows,["instrument_id","report_date","holder_name","source_api"])

def save_balance(symbol,market,max_reports=8):
    """Only verified total assets/liabilities; do not confuse current liabilities with total liabilities."""
    code=symbol.split(":")[1]
    if market=="CN":
        api="stock_balance_sheet_by_report_em"
        prefix="SH" if symbol.startswith("SSE:") else "BJ" if symbol.startswith("BSE:") else "SZ"
        records=fetch(api,{"symbol":prefix+code},timeout=75)
        found={}
        for row in records:
            d=as_date(row.get("REPORT_DATE"))
            if not d:continue
            fields={}
            for col,metric in (("TOTAL_ASSETS","total_assets"),("TOTAL_LIABILITIES","total_liabilities")):
                amount=decimal(row.get(col))
                if amount is not None:fields[metric]=(amount,col)
            if fields:found[d]=fields
    else:
        api="stock_financial_hk_report_em"
        records=fetch(api,{"stock":code,"symbol":"资产负债表","indicator":"年度"},timeout=75)
        found={}
        for row in records:
            d=as_date(row.get("REPORT_DATE"))
            if not d:continue
            names={"总资产":"total_assets","总负债":"total_liabilities"}
            code_name=names.get(row.get("STD_ITEM_NAME"))
            amount=decimal(row.get("AMOUNT"))
            if code_name and amount is not None:
                found.setdefault(d,{})[code_name]=(amount,row.get("STD_ITEM_NAME"))
    total=0
    with get_session_factory()() as s,s.begin():
        iid=instrument_id(s,symbol)
        if iid is None:raise ValueError("unknown stock "+symbol)
        for period in sorted(found,reverse=True)[:max_reports]:
            if market=="CN":currency="CNY"
            else:
                prior=s.execute(select(FinancialReport.currency).where(
                    FinancialReport.instrument_id==iid,FinancialReport.report_period==period,
                    FinancialReport.currency.is_not(None)).limit(1)).scalar_one_or_none()
                currency=prior
            rid=save_report(s,iid,period,market,"AKShare:"+api,currency)
            values=[{
                "report_id":rid,"metric_code":metric,"metric_value":amount,
                "reported_unit":"currency","reported_currency":currency,
                "segment_code":"consolidated","source_label":source_label,
                "fetched_at":datetime.now(timezone.utc),
            } for metric,(amount,source_label) in found[period].items()]
            total+=upsert(s,FinancialMetricValue,values,["report_id","metric_code","segment_code"])
    return total


def run(symbols, max_reports=8, max_valuation_days=1500, balance_only=False, kinds=None):
    summary={}
    for symbol in symbols:
        symbol=symbol.strip().upper()
        market="HK" if symbol.startswith("HKEX:") else "CN"
        result={}
        actions=(("balance_metrics",lambda:save_balance(symbol,market,max_reports)),) if balance_only else (
            ("profile",lambda:save_profile(symbol,market)),
            ("financial_metrics",lambda:save_financial(symbol,market,max_reports)),
            ("financial_periods",lambda:save_hk_reporting_periods(symbol,max_reports)),
            ("valuation_rows",lambda:save_valuation(symbol,market,max_valuation_days)),
            ("shareholder_rows",lambda:save_shareholders(symbol,market)),
        )
        for name,action in actions:
            if kinds is not None and name not in kinds:
                continue
            try:
                result[name]=action()
            except Exception as exc:
                result[name]={"error":type(exc).__name__+":"+str(exc)[:160]}
        summary[symbol]=result
        print(json.dumps({symbol:result},ensure_ascii=False,default=str),flush=True)
    return summary

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--symbols",default="SSE:600036,SZSE:002594,HKEX:00700,HKEX:00941")
    p.add_argument("--max-reports",type=int,default=8)
    p.add_argument("--max-valuation-days",type=int,default=1500)
    p.add_argument("--balance-only",action="store_true")
    p.add_argument("--kinds",default=None,help="comma-separated: profile,financial_metrics,valuation_rows,shareholder_rows,balance_metrics")
    args=p.parse_args()
    selected=[v for v in args.symbols.split(",") if v.strip()]
    allowed={"profile","financial_metrics","financial_periods","valuation_rows","shareholder_rows","balance_metrics"}
    kinds=set(x.strip() for x in args.kinds.split(",")) if args.kinds else None
    if kinds is not None and not kinds.issubset(allowed):
        p.error("unknown data category")
    run(selected,max_reports=max(1,min(50,args.max_reports)),max_valuation_days=max(1,min(5000,args.max_valuation_days)),balance_only=args.balance_only or kinds=={"balance_metrics"},kinds=kinds)

if __name__=="__main__":
    main()
