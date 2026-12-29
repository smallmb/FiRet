"""Verified index membership; never infer constituents from ticker names."""
from datetime import date,datetime,timezone,timedelta
import re
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from app.platform.database import get_engine
from app.modules.classification.models import index_member
from app.modules.market_analysis.models import index_breadth
from app.adapters.akshare.business import fetch
from app.platform.sync_log import log_sync
from app.modules.quotes.market_repository import get_index_bars
from app.modules.quotes.intraday_repository import shanghai_now

SPECS={
 "SSE:000001":("上证综合指数","index_stock_cons_csindex","000001",None),
 "SZSE:399001":("深证成指","index_stock_cons_sina","399001",500),
 "SSE:000300":("沪深300","index_stock_cons_csindex","000300",300),
 "SSE:000905":("中证500","index_stock_cons_csindex","000905",500),
 "SSE:000852":("中证1000","index_stock_cons_csindex","000852",1000),
}

def parse_members(index,api,rows,today,now):
 out={}
 for r in rows:
  code=str(r.get("成分券代码") or r.get("品种代码") or r.get("code") or "").zfill(6)
  if not re.fullmatch(r"[0-9]{6}",code):continue
  if api=="index_stock_cons_csindex":
   exchange=r.get("交易所");prefix={"上海证券交易所":"SSE","深圳证券交易所":"SZSE","北京证券交易所":"BSE"}.get(exchange)
   if not prefix:continue
   try:day=date.fromisoformat(str(r["日期"])[:10])
   except (ValueError,KeyError):continue
   effective=None
  else:
   # This specific index comprises Shenzhen-listed stocks. Observation date is
   # the retrieval date, not an invented source publication date.
   if index!="SZSE:399001" or (api=="index_stock_cons_sina" and r.get("symbol")!="sz"+code):continue
   prefix="SZSE";day=today
   try:effective=date.fromisoformat(str(r.get("纳入日期"))[:10])
   except ValueError:effective=None
  if day>today or (effective and effective>day):continue
  symbol=prefix+":"+code
  out[symbol]=dict(index_symbol=index,symbol=symbol,snapshot_date=day,source_api=api,effective_date=effective,fetched_at=now)
 return list(out.values())

def sync_constituents():
 for index,(name,api,code,expected) in SPECS.items():
  started=datetime.now(timezone.utc)
  try:
   rows=parse_members(index,api,fetch(api,{"symbol":code},timeout=90),shanghai_now().date(),started)
   if not rows or len({r["snapshot_date"] for r in rows})!=1 or (expected and len(rows)!=expected) or (index=="SSE:000001" and len(rows)<1800):raise ValueError("incomplete constituent snapshot")
   with get_engine().begin() as c:
    # Replace only the exact day's validated snapshot, atomically.
    c.execute(index_member.delete().where(index_member.c.index_symbol==index,index_member.c.snapshot_date==rows[0]["snapshot_date"]))
    for i in range(0,len(rows),500):c.execute(insert(index_member).values(rows[i:i+500]))
   log_sync("constituents:"+code,"success",started,datetime.now(timezone.utc),len(rows),None)
   print("constituents",index,len(rows),rows[0]["snapshot_date"],flush=True)
  except Exception as exc:
   log_sync("constituents:"+code,"failed",started,datetime.now(timezone.utc),0,str(exc)[:200])
   print("constituents",index,type(exc).__name__,str(exc)[:120],flush=True)

def compute_index_breadth(day,quotes,history):
 from app.modules.market_analysis.breadth import calculate_breadth,months_before
 by_symbol={q["symbol"]:q for q in quotes}
 for index,(name,api,code,expected) in SPECS.items():
  with get_engine().connect() as c:
   rows=c.execute(text("""SELECT symbol,snapshot_date,source_api FROM rel_index_constituent WHERE index_symbol=:index
     AND snapshot_date=(SELECT max(snapshot_date) FROM rel_index_constituent WHERE index_symbol=:index AND snapshot_date<=:day)"""),dict(index=index,day=day)).mappings().all()
  if not rows:continue
  selected=[by_symbol[r["symbol"]] for r in rows if r["symbol"] in by_symbol]
  if not selected:continue
  bars=get_index_bars(index,day-timedelta(days=550))
  current=next((b["close"] for b in reversed(bars) if str(b["time"])[:10]==day.isoformat()),None)
  benchmark={"symbol":index,"name":name,"price":current}
  for k,m in (("month",1),("quarter",3)):
   values=[b["close"] for b in bars if str(b["time"])[:10]<=months_before(day,m).isoformat()]
   benchmark[k+"_close"]=values[-1] if values else None
  data=calculate_breadth(selected,history,benchmark,day)
  data.update(universe_size=len(rows),constituent_date=rows[0]["snapshot_date"].isoformat(),source_api=rows[0]["source_api"])
  now=datetime.now(timezone.utc)
  with get_engine().begin() as c:
   stmt=insert(index_breadth).values(index_symbol=index,trade_date=day,payload=data,computed_at=now)
   c.execute(stmt.on_conflict_do_update(index_elements=["index_symbol","trade_date"],set_={"payload":stmt.excluded.payload,"computed_at":stmt.excluded.computed_at}))
