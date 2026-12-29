from datetime import datetime,timezone,timedelta
from decimal import Decimal,InvalidOperation
from zoneinfo import ZoneInfo
import math
SH=ZoneInfo("Asia/Shanghai")

def millis(value):
    if type(value) is not int:return None
    try:
        t=datetime.fromtimestamp(value/1000,timezone.utc)
        return t if 1990<=t.year and t<=datetime.now(timezone.utc)+timedelta(seconds=2) else None
    except (OverflowError,OSError,ValueError):return None

def finite(v):
    if v is None or isinstance(v,bool):return None
    try:
        d=Decimal(str(v))
        return d if d.is_finite() and abs(d)<Decimal("1e24") else None
    except (ValueError,InvalidOperation,TypeError):return None

def bars(items,start,end):
    out={}
    for r in items:
        t=millis(r.get("date_ms"))
        if not t:continue
        day=t.astimezone(SH).date()
        if not start<=day<=end:continue
        row={k:finite(r.get(src)) for k,src in (("open","open_price"),("high","high_price"),("low","low_price"),("close","close_price"),("volume","volume"),("turnover","turnover"))}
        if any(v is None for v in row.values()) or min(row[k] for k in ("open","high","low","close"))<=0 or min(row["volume"],row["turnover"])<0:continue
        if not row["low"]<=min(row["open"],row["close"])<=max(row["open"],row["close"])<=row["high"]:continue
        out[day]={"time":day.isoformat(),**row}
    return list(out.values())

def groups(data,requested):
    if not isinstance(data.get("item"),list):raise ValueError("missing item array")
    return {r["thscode"]:r for r in data["item"] if isinstance(r,dict) and r.get("thscode") in requested}

def news(data,symbol=None,flash=False):
    from app.modules.news.normalization import normalize_direct
    rows=data.get("items")
    if not isinstance(rows,list):raise ValueError("missing items")
    normalized=[]
    for r in rows:
        if not isinstance(r,dict):continue
        t=millis(r.get("create_time_ms" if flash else "publish_time_ms"))
        if not t:continue
        # Only retain valid publisher-provided HTTP links. Encoded non-URLs are not fabricated.
        normalized.append({"标题":r.get("title"),"摘要":r.get("summary"),"链接":r.get("encoded_url" if flash else "jump_url"),
                           "发布时间":t.isoformat(),"external_id":r.get("seq" if flash else "id")})
    articles=normalize_direct(normalized,max_items=len(normalized))
    links={a["dedupe_key"]:[(symbol,"fuyao_timeline","同花顺个股分时新闻标的："+symbol)] for a in articles} if symbol else {}
    return articles,links


FIN={
 "income":{"operating_income":"revenue","operating_costs":"cost_of_revenue","net_profit":"net_profit","parent_holder_net_profit":"net_profit_parent","basic_eps":"eps_basic"},
 "balance":{"assets_total":"total_assets","total_debt":"total_liabilities","holder_equity_total":"total_equity"},
 "cashflow":{"act_cash_flow_net":"operating_cash_flow"},
}

def annual_records(kind,symbol,items):
    from app.adapters.fuyao.client import thscode
    for r in items:
        period=millis(r.get("period_end_ms"));disclosed=millis(r.get("report_date_ms"))
        # Only annual periods are mapped into the existing annual statement contract.
        if not period or r.get("thscode")!=thscode(symbol) or r.get("period")!="annual" or r.get("currency")!="CNY":continue
        day=period.astimezone(SH).date()
        if (day.month,day.day)!=(12,31):continue
        vals={target:(finite(r.get(src)),src) for src,target in FIN[kind].items() if finite(r.get(src)) is not None}
        if not vals:continue
        yield day, disclosed.astimezone(SH).date() if disclosed else None, vals



def primary_industry(item):
    nodes=item.get("index_list")
    if not isinstance(nodes,list):return None
    inds=[r for r in nodes if isinstance(r,dict) and r.get("type")=="industry" and r.get("thscode") and r.get("name")]
    if len(inds)!=1:return None
    return inds[0]
