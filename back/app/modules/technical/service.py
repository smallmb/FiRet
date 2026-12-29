"""Technical indicator and three-gauge rating from PostgreSQL OHLCV, not live market calls."""
from datetime import datetime, timezone
from decimal import Decimal
import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from app.platform.database import get_session_factory
from app.modules.instruments.instrument_model import InstrumentDimension
from app.modules.quotes.models import AStockDailyBar, HKStockDailyBar
from app.modules.technical.models import TechnicalIndicator, TechnicalRating

INTERVALS={"1D":"D","1W":"W-SUN","1M":"M","1Y":"Y"}
VERSION="v1"

def aggregate(frame, interval):
    if interval=="1D":return frame
    parts=frame.groupby(frame.index.to_period(INTERVALS[interval]))
    result=parts.agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"})
    result["last_date"]=parts.apply(lambda p:p.index.max())
    return result.set_index("last_date").sort_index()

def calculate(frame):
    close=frame["close"].astype(float)
    high=frame["high"].astype(float)
    low=frame["low"].astype(float)
    results=[]
    def put(name,value,section,signal):
        if pd.notna(value) and np.isfinite(value):
            results.append((name,float(value),section,int(signal)))
    price=close.iloc[-1]
    for n in (10,20,30,50,100,200):
        for prefix,s in (("SMA",close.rolling(n,min_periods=n).mean()),
                         ("EMA",close.ewm(span=n,min_periods=n,adjust=False).mean())):
            value=s.iloc[-1]
            if pd.notna(value):
                put(prefix+str(n),value,"ma",1 if price>value else -1 if price<value else 0)
    diff=close.diff()
    gains=diff.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    losses=(-diff.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    series = 100 - 100 / (1 + gains / losses.replace(0, np.nan))
    series = series.mask((losses == 0) & (gains > 0), 100.0)
    series = series.mask((losses == 0) & (gains == 0), 50.0)
    rsi = series.iloc[-1]
    if pd.notna(rsi):put("RSI14",rsi,"osc",-1 if rsi>70 else 1 if rsi<30 else 0)
    ema12=close.ewm(span=12,min_periods=26,adjust=False).mean()
    ema26=close.ewm(span=26,min_periods=26,adjust=False).mean()
    macd=ema12-ema26
    hist=(macd-macd.ewm(span=9,min_periods=9,adjust=False).mean()).iloc[-1]
    if pd.notna(hist):put("MACD_HIST",hist,"osc",1 if hist>0 else -1 if hist<0 else 0)
    h14=high.rolling(14,min_periods=14).max()
    l14=low.rolling(14,min_periods=14).min()
    den=(h14-l14).replace(0,np.nan)
    k=(100*(close-l14)/den).iloc[-1]
    if pd.notna(k):put("STOCH_K14",k,"osc",-1 if k>80 else 1 if k<20 else 0)
    wr=(-100*(h14-close)/den).iloc[-1]
    if pd.notna(wr):put("WILLIAMS_R14",wr,"osc",-1 if wr>-20 else 1 if wr<-80 else 0)
    typical=(high+low+close)/3
    avg=typical.rolling(20,min_periods=20).mean()
    dev=typical.rolling(20,min_periods=20).apply(lambda x:np.mean(np.abs(x-np.mean(x))),raw=True)
    cci=((typical-avg)/(0.015*dev.replace(0,np.nan))).iloc[-1]
    if pd.notna(cci):put("CCI20",cci,"osc",-1 if cci>100 else 1 if cci<-100 else 0)
    mom=(close-close.shift(10)).iloc[-1]
    if pd.notna(mom):put("MOM10",mom,"osc",1 if mom>0 else -1 if mom<0 else 0)
    median=(high+low)/2
    ao=(median.rolling(5,min_periods=5).mean()-median.rolling(34,min_periods=34).mean()).iloc[-1]
    if pd.notna(ao):put("AO",ao,"osc",1 if ao>0 else -1 if ao<0 else 0)
    return results

def get_bars(symbol,adjust):
    table=HKStockDailyBar if symbol.startswith("HKEX:") else AStockDailyBar
    with get_session_factory()() as s:
        values=s.execute(select(table.trade_date,table.open,table.high,table.low,table.close,table.volume)
                         .where(table.symbol==symbol,table.adjust_mode==adjust).order_by(table.trade_date)).all()
    if not values:return None
    df=pd.DataFrame(values,columns=["trade_date","open","high","low","close","volume"])
    df["trade_date"]=pd.to_datetime(df["trade_date"])
    for k in ("open","high","low","close","volume"):
        df[k]=pd.to_numeric(df[k],errors="coerce")
    return df.set_index("trade_date").dropna(subset=["open","high","low","close"]).sort_index()

def evaluate(symbol,interval="1D",adjust="none", *, data=None):
    if interval not in INTERVALS or adjust not in ("none","qfq","hfq"):
        raise ValueError("invalid interval or adjust mode")
    data=get_bars(symbol,adjust) if data is None else data
    if data is None or data.empty:return {"symbol":symbol,"interval":interval,"status":"no_bars"}
    df=aggregate(data,interval)
    if len(df)<15:return {"symbol":symbol,"interval":interval,"status":"insufficient_history","bars":len(df)}
    computed=calculate(df)
    if not computed:return {"symbol":symbol,"interval":interval,"status":"insufficient_indicators"}
    today=df.index[-1].date()
    with get_session_factory()() as s,s.begin():
        iid=s.execute(select(InstrumentDimension.instrument_id).where(
            InstrumentDimension.symbol==symbol,InstrumentDimension.instrument_type=="stock")).scalar_one_or_none()
        if iid is None:raise ValueError("unknown stock "+symbol)
        for name,value,section,signal in computed:
            row={
                "instrument_id":iid,"as_of":today,"interval":interval,"adjust_mode":adjust,
                "indicator_code":name,"value":Decimal(str(round(value,10))),"signal":signal,
                "calculation_version":VERSION,"calculated_at":datetime.now(timezone.utc),
            }
            stmt=pg_insert(TechnicalIndicator).values(row)
            session_cols=("value","signal","calculation_version","calculated_at")
            s.execute(stmt.on_conflict_do_update(index_elements=(
                "instrument_id","as_of","interval","adjust_mode","indicator_code"),
                set_={k:getattr(stmt.excluded,k) for k in session_cols}))
        def counts(section):
            values=[sig for _,_,kind,sig in computed if kind==section]
            return values.count(1),values.count(0),values.count(-1)
        ob,on,os=counts("osc")
        mb,mn,ms=counts("ma")
        all_sig=[r[3] for r in computed]
        rating={
            "instrument_id":iid,"as_of":today,"interval":interval,"adjust_mode":adjust,
            "oscillator_buy":ob,"oscillator_neutral":on,"oscillator_sell":os,
            "ma_buy":mb,"ma_neutral":mn,"ma_sell":ms,
            "overall_buy":all_sig.count(1),"overall_neutral":all_sig.count(0),"overall_sell":all_sig.count(-1),
            "overall_score":Decimal(str(round(sum(all_sig)/len(all_sig),6))),
            "calculation_version":VERSION,"calculated_at":datetime.now(timezone.utc),
        }
        stmt=pg_insert(TechnicalRating).values(rating)
        s.execute(stmt.on_conflict_do_update(
            index_elements=("instrument_id","as_of","interval","adjust_mode"),
            set_={k:getattr(stmt.excluded,k) for k in rating if k not in ("instrument_id","as_of","interval","adjust_mode")}))
    return {
        "symbol":symbol,"interval":interval,"as_of":today.isoformat(),"status":"success",
        "indicator_count":len(computed),"overall_score":float(rating["overall_score"]),
        "oscillator":{"buy":ob,"neutral":on,"sell":os},
        "moving_average":{"buy":mb,"neutral":mn,"sell":ms},
    }
