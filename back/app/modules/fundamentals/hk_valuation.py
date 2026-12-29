"""HK historical valuation ratios from AKShare, filtered to real HK trading days."""
from __future__ import annotations
from datetime import datetime,timezone
from decimal import Decimal,InvalidOperation
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from app.platform.database import get_session_factory
from app.adapters.akshare.business import fetch
from app.modules.instruments.instrument_model import InstrumentDimension
from app.modules.fundamentals.models import DailyValuation
from app.modules.quotes.models import HKStockDailyBar

def parse_date(v):
    from datetime import date
    if not v:return None
    try:return date.fromisoformat(str(v)[:10])
    except (ValueError,TypeError):return None

def ratio(v):
    if v is None or isinstance(v,bool):return None
    try:
        result=Decimal(str(v).strip())
        return result if result.is_finite() and abs(result)<1000000 else None
    except (InvalidOperation,ValueError):return None

def save_hk_valuation(symbol:str,max_days:int=300)->int:
    if not symbol.startswith("HKEX:"):raise ValueError("HK only")
    code=symbol[5:]
    # Do not import ambiguous market-cap units without official verification.
    values={}
    for indicator,column in (("市盈率(TTM)","pe_ttm"),("市净率","pb")):
        rows=fetch("stock_hk_valuation_baidu",{
            "symbol":code,"indicator":indicator,"period":"近一年",
        },timeout=55)
        for row in rows:
            d=parse_date(row.get("date"));val=ratio(row.get("value"))
            if d is None or val is None:continue
            values.setdefault(d,{})[column]=val
    if not values:return 0
    with get_session_factory()() as s,s.begin():
        iid=s.execute(select(InstrumentDimension.instrument_id).where(
            InstrumentDimension.symbol==symbol,InstrumentDimension.instrument_type=="stock")).scalar_one_or_none()
        if iid is None:raise ValueError("unknown symbol "+symbol)
        dates=set(s.execute(select(HKStockDailyBar.trade_date).where(
            HKStockDailyBar.symbol==symbol,HKStockDailyBar.adjust_mode=="none",
            HKStockDailyBar.trade_date.in_(list(values)),
        )).scalars())
        eligible=sorted(d for d in dates if d in values)[-max_days:]
        if not eligible:return 0
        n=0
        for d in eligible:
            vals=values[d]
            if "pe_ttm" not in vals and "pb" not in vals:continue
            item={
                "instrument_id":iid,"trade_date":d,"currency":"HKD",
                "source":"AKShare","source_api":"stock_hk_valuation_baidu",
                "fetched_at":datetime.now(timezone.utc),**vals,
            }
            stmt=pg_insert(DailyValuation).values(item)
            # Preserve existing market-cap or share-count fields, if independently confirmed.
            changes={key:getattr(stmt.excluded,key) for key in (
                "source","source_api","fetched_at",*vals.keys(),
            )}
            s.execute(stmt.on_conflict_do_update(
                index_elements=["instrument_id","trade_date"],set_=changes,
            ))
            n+=1
    return n
