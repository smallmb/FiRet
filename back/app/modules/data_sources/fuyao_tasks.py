"""Durable Fuyao capability queue and raw source observations."""
from datetime import datetime,timezone,timedelta
from sqlalchemy import select,text,func
from sqlalchemy.dialects.postgresql import insert
from app.platform.database import get_engine
from app.modules.data_sources.fuyao_models import task,raw

KINDS=("industry","valuation","news","history","income","balance","cashflow")
SIZE={"industry":100,"valuation":100,"news":1,"history":10,"income":10,"balance":10,"cashflow":10}
DAYS={"industry":30,"valuation":1,"news":14,"history":7,"income":7,"balance":7,"cashflow":7}

def now():return datetime.now(timezone.utc)

def seed():
    # Store per-symbol progress rather than an offset into a mutable universe.
    with get_engine().begin() as c:
        rows=c.execute(text("""SELECT i.symbol,
         CASE WHEN EXISTS(SELECT 1 FROM rel_news_stock n WHERE n.instrument_id=i.instrument_id) THEN 100 ELSE 10 END news_priority,
         CASE WHEN EXISTS(SELECT 1 FROM fact_valuation_daily v WHERE v.instrument_id=i.instrument_id) THEN 100 ELSE 10 END val_priority
         FROM dim_instrument i JOIN dim_a_stock a USING(symbol)
         WHERE i.market='CN' AND i.instrument_type='stock' AND i.is_active AND a.is_active
         AND i.symbol ~ '^(SSE|SZSE|BSE):[0-9]{6}$' ORDER BY i.symbol""")).mappings().all()
        values=[dict(capability=k,symbol=r["symbol"],priority=r["news_priority"] if k=="news" else r["val_priority"] if k=="valuation" else 100) for k in KINDS for r in rows]
        for i in range(0,len(values),500):
            c.execute(insert(task).values(values[i:i+500]).on_conflict_do_nothing())
    return len(rows)

def due(kind):
    with get_engine().connect() as c:
        return [dict(r) for r in c.execute(select(task).where(task.c.capability==kind,task.c.next_run_at<=func.now()).order_by(task.c.last_success_at.is_not(None),task.c.priority,task.c.next_run_at,task.c.symbol).limit(SIZE[kind])).mappings()]

def mark(c,t,status,count=0,cursor=None,error=None,delay=None):
    success=status in ("done","partial")
    due_at=now()+ (delay if delay is not None else timedelta(days=DAYS[t["capability"]]))
    values=dict(status=status,next_run_at=due_at,cursor=cursor,last_error=error,attempts=0 if success else t["attempts"]+1,rows_written=task.c.rows_written+count)
    if success:values["last_success_at"]=now()
    c.execute(task.update().where(task.c.capability==t["capability"],task.c.symbol==t["symbol"]).values(**values))

def stage(c,kind,symbol,payload,observed):
    stmt=insert(raw).values(capability=kind,symbol=symbol,observed_at=observed,fetched_at=now(),payload=payload)
    c.execute(stmt.on_conflict_do_update(index_elements=["capability","symbol"],set_={k:getattr(stmt.excluded,k) for k in ("observed_at","fetched_at","payload")}))
