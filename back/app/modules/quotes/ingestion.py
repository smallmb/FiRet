"""Validated daily bars: add missing records without overwriting existing facts."""
from datetime import datetime,timezone
from sqlalchemy.dialects.postgresql import insert
from app.modules.quotes.models import AStockDailyBar

def insert_missing_daily_bars(c,symbol,valid,*,provider,source_api):
    from app.modules.quotes.market_repository import _bar_row
    rows=[_bar_row(symbol,r,currency="CNY",provider=provider,source_api=source_api,now=datetime.now(timezone.utc),adjust_mode="none") for r in valid]
    count=0
    for i in range(0,len(rows),500):
        stmt=insert(AStockDailyBar).values(rows[i:i+500]).on_conflict_do_nothing(index_elements=["symbol","trade_date","adjust_mode"]).returning(AStockDailyBar.id)
        count+=len(c.execute(stmt).all())
    return count,len(valid)
