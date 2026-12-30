"""Completed-session statistics; no requests to upstream on the API path."""
from datetime import date, timedelta
from collections import defaultdict
from threading import RLock
from time import monotonic
from sqlalchemy import text
from app.platform.database import get_engine
from app.modules.quotes.market_repository import get_quotes
from app.modules.quotes.intraday_repository import shanghai_now
from app.modules.quotes.delayed_snapshot_repository import market_rows
from app.modules.quotes.published_market import market_movers, published_market
_cache={}
_lock=RLock()

def snapshot(market, *, closing_only=False):
 # 总览缓存与已发布批次绑定，发布新批次后立即重新计算。
 if closing_only:
  universe=get_quotes(market)
  day,quotes,meta=market_rows(universe,market,shanghai_now(),closing_only=True)
 else:
  universe,quotes,meta=published_market(market)
  day=date.fromisoformat(meta.pop("session_date"))
 signature=(meta.get("snapshot_finished_at"),meta.get("quote_as_of"),len(quotes))
 with _lock:
  cached=_cache.get((market,closing_only))
  if cached and monotonic()-cached[0]<120 and cached[2]==signature:return cached[1]
  prefix="hk" if market=="HKEX" else "a"
  currency="HKD" if market=="HKEX" else "CNY"
  quotes=[q for q in quotes if q.get("currency")==currency]
  baseline=day-timedelta(days=30)
  period_targets={
   "1w":day-timedelta(days=7),"1m":baseline,"3m":day-timedelta(days=90),
   "6m":day-timedelta(days=180),"ytd":day.replace(month=1,day=1)-timedelta(days=1),
   "1y":day-timedelta(days=365),"5y":day-timedelta(days=365*5),"10y":day-timedelta(days=365*10),
  }
  with get_engine().connect() as c:
   c.exec_driver_sql("SET LOCAL statement_timeout='35s'")
   history=c.execute(text(f"""SELECT symbol,
      (array_agg(volume ORDER BY trade_date DESC) FILTER(WHERE volume IS NOT NULL))[1:10] recent_volumes,
      (array_agg(close ORDER BY trade_date DESC) FILTER(WHERE trade_date<=:baseline))[1] base,
      (array_agg(trade_date ORDER BY trade_date DESC) FILTER(WHERE trade_date<=:baseline))[1] base_day
      FROM fact_{prefix}_stock_daily_bar WHERE adjust_mode='none' AND trade_date BETWEEN :start AND :end
      GROUP BY symbol"""),dict(baseline=baseline,start=day-timedelta(days=45),end=day-timedelta(days=1))).mappings().all()
   dimension_table="dim_hk_stock" if prefix=="hk" else "dim_a_stock"
   classification=c.execute(text(f"""SELECT d.symbol,trim(d.sector) sector,trim(d.industry) name,
     v.market_cap,v.dividend_yield_percent,v.trade_date valuation_date
     FROM {dimension_table} d
     LEFT JOIN dim_instrument i ON i.symbol=d.symbol AND i.instrument_type='stock'
     LEFT JOIN LATERAL (SELECT market_cap,dividend_yield_percent,trade_date FROM fact_valuation_daily
       WHERE instrument_id=i.instrument_id AND trade_date<=:day AND currency=:currency
       ORDER BY trade_date DESC LIMIT 1) v ON true
     WHERE d.is_active AND NOT d.is_delisted AND nullif(trim(d.sector),'') IS NOT NULL AND nullif(trim(d.industry),'') IS NOT NULL"""),
     dict(day=day,currency=currency)).mappings().all()
   sector_catalog=[]
   if prefix=="a":
    sector_catalog=c.execute(text("""SELECT name,source_code,display_order
      FROM dim_industry WHERE scheme_code='tradingview_cn' AND node_type='sector' AND is_active
      ORDER BY display_order NULLS LAST,name""")).mappings().all()
   period_baselines={}
   symbols=list(dict.fromkeys(x["symbol"] for x in classification))
   if symbols:
    symbol_values=[];period_values=[];query_params={}
    for index,symbol in enumerate(symbols):
     key=f"symbol_{index}";symbol_values.append(f"(:{key})");query_params[key]=symbol
    for index,(period,target) in enumerate(period_targets.items()):
     period_key=f"period_{index}";target_key=f"target_{index}"
     period_values.append(f"(:{period_key}, :{target_key})")
     query_params[period_key]=period;query_params[target_key]=target
    rows=c.execute(text(f"""WITH selected_symbols(symbol) AS (VALUES {','.join(symbol_values)}),
       targets(period,target_date) AS (VALUES {','.join(period_values)})
       SELECT s.symbol,t.period,b.trade_date,b.close
       FROM selected_symbols s CROSS JOIN targets t
       LEFT JOIN LATERAL (SELECT trade_date,close FROM fact_{prefix}_stock_daily_bar
         WHERE symbol=s.symbol AND adjust_mode='none' AND trade_date<=t.target_date
         ORDER BY trade_date DESC LIMIT 1) b ON TRUE
       UNION ALL
       SELECT s.symbol,'all',b.trade_date,b.close
       FROM selected_symbols s
       LEFT JOIN LATERAL (SELECT trade_date,close FROM fact_{prefix}_stock_daily_bar
         WHERE symbol=s.symbol AND adjust_mode='none' ORDER BY trade_date LIMIT 1) b ON TRUE"""),query_params).mappings().all()
    for row in rows:
     if row["trade_date"] is not None and row["close"] is not None:
      period_baselines.setdefault(row["symbol"],{})[row["period"]]=(row["trade_date"],float(row["close"]))
  hist={x["symbol"]:x for x in history};by_symbol={x["symbol"]:x for x in classification}
  industry_groups=defaultdict(list);sector_groups=defaultdict(list);members=[];enriched=[]
  industry_member_counts=defaultdict(int);sector_member_counts=defaultdict(int)
  for classification_row in classification:
   sector_name=classification_row["sector"]
   industry_name=classification_row["name"]
   industry_key=f"{sector_name}::{industry_name}"
   industry_member_counts[industry_key]+=1
   sector_member_counts[sector_name]+=1
  for row in quotes:
   q=dict(row);h=hist.get(q["symbol"],{});volumes=h.get("recent_volumes") or []
   avg=sum(volumes)/10 if len(volumes)==10 else None
   q["relative_volume"]=q["volume"]/float(avg) if avg and q.get("volume_unit")=="share" else None
   low=q.get("low");high=q.get("high")
   q["volatility"]=(high-low)/low*100 if low and high and 0<low<=high else None
   base=h.get("base")
   q["return_1m"]=(q["price"]/float(base)-1)*100 if base and h["base_day"]>=baseline-timedelta(days=7) else None
   for period,target in period_targets.items():
    base_row=period_baselines.get(q["symbol"],{}).get(period)
    q[f"return_{period}"]=(q["price"]/base_row[1]-1)*100 if base_row and base_row[0]>=target-timedelta(days=7) else None
   all_base=period_baselines.get(q["symbol"],{}).get("all")
   q["return_all"]=(q["price"]/all_base[1]-1)*100 if all_base else None
   cl=by_symbol.get(q["symbol"])
   if cl:
    sector_name=cl["sector"]
    industry_key=f"{sector_name}::{cl['name']}"
    q.update(valuation_date=cl['valuation_date'].isoformat() if cl['valuation_date'] else None,sector=sector_name,industry_id=industry_key,industry=cl["name"],parent_id=sector_name,parent_name=sector_name,market_cap=float(cl["market_cap"]) if cl["market_cap"] is not None else None,dividend_yield=float(cl["dividend_yield_percent"]) if cl["dividend_yield_percent"] is not None else None)
    industry_groups[industry_key].append(q);sector_groups[sector_name].append(q);members.append(q)
   enriched.append(q)
  industries=[]
  def aggregate(iid,rows,name,member_count):
   def avg(key):
    weighted=[(q["market_cap"],q[key]) for q in rows if q.get(key) is not None and (q.get("market_cap") or 0)>0]
    if weighted:
     total_cap=sum(cap for cap,_ in weighted)
     if total_cap>0:return sum(cap*val for cap,val in weighted)/total_cap
    values=[q[key] for q in rows if q.get(key) is not None]
    return sum(values)/len(values) if values else None
   caps=[q["market_cap"] for q in rows if q.get("market_cap") is not None]
   performance_coverage={period:sum(q.get(f"return_{period}") is not None for q in rows) for period in (*period_targets,"all")}
   return dict(industry_id=iid,name=name,stock_count=len(rows),member_count=member_count,
    change_percent=avg("change_percent"),return_1m=avg("return_1m"),volume=sum(q["volume"] for q in rows),turnover=sum(q["turnover"] for q in rows),market_cap=sum(caps) if caps else None,cap_coverage=len(caps),dividend_yield=avg("dividend_yield"),month_coverage=sum(q["return_1m"] is not None for q in rows),performance_coverage=performance_coverage) | {f"return_{period}":avg(f"return_{period}") for period in (*period_targets,"all")}
  for iid,rows in industry_groups.items():
   industries.append(aggregate(iid,rows,rows[0]["industry"],industry_member_counts[iid]) | {"parent_id":rows[0]["parent_id"],"parent_name":rows[0]["parent_name"]})
  sectors=[aggregate(name,rows,name,sector_member_counts[name]) | {"industry_count":len({q["industry_id"] for q in rows})} for name,rows in sector_groups.items()]
  sector_names={item["name"] for item in sectors}
  for node in sector_catalog:
   if node["name"] in sector_names:continue
   sectors.append({"industry_id":node["name"],"name":node["name"],"stock_count":0,"member_count":0,
    "change_percent":None,"return_1m":None,"volume":0,"turnover":0,"market_cap":None,"cap_coverage":0,
    "dividend_yield":None,"month_coverage":0,"performance_coverage":{period:0 for period in (*period_targets,"all")},
    **{f"return_{period}":None for period in (*period_targets,"all")},"industry_count":0,"source_code":node["source_code"]})
  classification_name="TradingView中国股票当前分类" if prefix=="a" else "股票维度表当前分类"
  result=dict(session_date=day.isoformat(),market=market,currency=currency,**meta,quote_count=len(quotes),classified_count=len(classification),matched_count=len(members),classification=classification_name,method="板块表现为成分股总市值加权未复权收益（缺市值时回退等权）；日内振幅=(最高-最低)/最低；量比=截至快照的当日累计量/前10个完整交易日日均量（非同一时刻量比）",industries=industries,sectors=sectors,members=members,quotes=enriched)
  _cache[(market,closing_only)]=(monotonic(),result,signature)
  return result

def rankings(data,limit,keys=("volume","active","volatile","unusual","gainers","losers")):
 """只为当前页面计算需要的排行榜，并限制返回的记录数。"""
 common=market_movers(data["quotes"],limit) if any(key!="unusual" for key in keys) else {}
 result={}
 for key in keys:
  if key=="unusual":
   rows=[q for q in data["quotes"] if q.get("relative_volume") is not None]
   result[key]=sorted(rows,key=lambda q:(-q["relative_volume"],q["symbol"]))[:limit]
  elif key=="volatile":
   result[key]=[{**q,"volatility":q["volatility"]*100} for q in common[key]]
  else:result[key]=common[key]
 return result

def ranking_coverage(data):
 """统计各排行榜有效行情行数，不为计数对整批股票执行排序。"""
 fields={"volume":"volume","active":"turnover","volatile":"volatility","unusual":"relative_volume"}
 coverage={key:sum(q.get(field) is not None for q in data["quotes"]) for key,field in fields.items()}
 coverage["gainers"]=sum(q.get("change_percent") is not None and q["change_percent"]>0 for q in data["quotes"])
 coverage["losers"]=sum(q.get("change_percent") is not None and q["change_percent"]<0 for q in data["quotes"])
 return coverage
