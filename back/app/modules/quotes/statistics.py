"""Market beta calculated from aligned historical daily returns, not external estimates."""
from __future__ import annotations
from datetime import timedelta
from sqlalchemy import select
from app.platform.database import get_session_factory
from app.modules.quotes.models import AStockDailyBar, HKStockDailyBar, MainlandIndexDailyBar, HKIndexDailyBar

BENCHMARKS={"CN":("SSE:000300","沪深300指数"),"HK":("HKEX:HSI","恒生指数")}

def risk_statistics(symbol:str):
    market="HK" if symbol.startswith("HKEX:") else "CN"
    bench_symbol,bench_name=BENCHMARKS[market]
    stocks=HKStockDailyBar if market=="HK" else AStockDailyBar
    index=HKIndexDailyBar if market=="HK" else MainlandIndexDailyBar
    with get_session_factory()() as session:
        stock_rows=session.execute(select(stocks.trade_date,stocks.close).where(
            stocks.symbol==symbol,stocks.adjust_mode=="none",
        ).order_by(stocks.trade_date.desc()).limit(400)).all()
        index_rows=session.execute(select(index.trade_date,index.close).where(
            index.symbol==bench_symbol,
        ).order_by(index.trade_date.desc()).limit(400)).all()
    if not stock_rows or not index_rows:
        return {"symbol":symbol,"beta_1y":None,"status":"no_history",
            "benchmark_symbol":bench_symbol,"benchmark_name":bench_name,"sample_size":0}
    import pandas as pd
    left=pd.Series({d:float(v) for d,v in stock_rows if v is not None and v>0})
    right=pd.Series({d:float(v) for d,v in index_rows if v is not None and v>0})
    if left.empty or right.empty:
        return {"symbol":symbol,"beta_1y":None,"status":"no_history",
            "benchmark_symbol":bench_symbol,"benchmark_name":bench_name,"sample_size":0}
    closes=pd.concat([left.rename("stock"),right.rename("benchmark")],axis=1,
                     join="inner").sort_index().tail(253)
    returns=closes.pct_change(fill_method=None).dropna()
    if len(returns)<60 or returns["benchmark"].var(ddof=1)<=0:
        return {"symbol":symbol,"beta_1y":None,"status":"insufficient_history",
            "benchmark_symbol":bench_symbol,"benchmark_name":bench_name,
            "sample_size":len(returns)}
    beta=returns["stock"].cov(returns["benchmark"])/returns["benchmark"].var(ddof=1)
    return {
        "symbol":symbol,"beta_1y":round(float(beta),4),"status":"computed",
        "benchmark_symbol":bench_symbol,"benchmark_name":bench_name,
        "sample_size":int(len(returns)),
        "as_of":returns.index[-1].isoformat(),
        "window":"last_252_joint_trading_returns",
        "method":"covariance(stock_returns,benchmark_returns)/variance(benchmark_returns)",
        "adjust_mode":"none",
    }
