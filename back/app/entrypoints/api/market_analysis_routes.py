from fastapi import APIRouter,HTTPException,Query
from app.modules.instruments.codes import RETIRED_INDICES
from sqlalchemy import text
from app.platform.database import get_engine
from app.modules.market_analysis.statistics import snapshot,rankings,ranking_coverage
from app.modules.macro.indicators import DISPLAY_META
from app.modules.macro.country_detail import get_china_economy_detail
router=APIRouter(prefix="/api/v1/market",tags=["market-analysis"])
TRADINGVIEW_SCHEME="tradingview_cn"

def _resolve_sector_id(connection, raw: str) -> int | None:
    """支持数值 ID、中文板块名或英文 source_code/slug 解析为 dim_industry.industry_id。"""
    value = raw.strip()
    if not value:
        return None
    if value.isdigit():
        return int(value)
    row = connection.execute(text("""
        SELECT industry_id
        FROM dim_industry
        WHERE scheme_code=:scheme_code AND node_type='sector' AND is_active
          AND (name=:val OR source_code=:val OR source_code LIKE :suffix)
        ORDER BY CASE WHEN name=:val THEN 0 WHEN source_code=:val THEN 1 ELSE 2 END, industry_id
        LIMIT 1
    """), {"scheme_code": TRADINGVIEW_SCHEME, "val": value, "suffix": f"%/{value}"}).scalar_one_or_none()
    return int(row) if row is not None else None


def _resolve_industry_id(connection, raw: str) -> int | None:
    """支持数值 ID、「板块::行业」复合键、中文行业名或英文 source_code/slug 解析。"""
    value = raw.strip()
    if not value:
        return None
    if value.isdigit():
        return int(value)
    if "::" in value:
        sector_name, ind_name = (part.strip() for part in value.split("::", 1))
        row = connection.execute(text("""
            SELECT ind.industry_id
            FROM dim_industry ind
            JOIN dim_industry sec ON sec.industry_id=ind.parent_id
              AND sec.scheme_code=ind.scheme_code AND sec.node_type='sector' AND sec.is_active
            WHERE ind.scheme_code=:scheme_code AND ind.node_type='industry' AND ind.is_active
              AND sec.name=:sector_name AND ind.name=:ind_name
            LIMIT 1
        """), {"scheme_code": TRADINGVIEW_SCHEME, "sector_name": sector_name, "ind_name": ind_name}).scalar_one_or_none()
        if row is not None:
            return int(row)
        value = ind_name
    row = connection.execute(text("""
        SELECT industry_id
        FROM dim_industry
        WHERE scheme_code=:scheme_code AND node_type='industry' AND is_active
          AND (name=:val OR source_code=:val OR source_code LIKE :suffix)
        ORDER BY CASE WHEN name=:val THEN 0 WHEN source_code=:val THEN 1 ELSE 2 END, industry_id
        LIMIT 1
    """), {"scheme_code": TRADINGVIEW_SCHEME, "val": value, "suffix": f"%/{value}"}).scalar_one_or_none()
    return int(row) if row is not None else None


def _normalize_analysis_filter(sector_id: str | None, industry_id: str | None) -> tuple[str | None, str | None]:
    """若分析接口收到数值 ID，自动解析为快照成员使用的板块名 / 板块::行业键。"""
    if (sector_id and sector_id.strip().isdigit()) or (industry_id and industry_id.strip().isdigit()):
        with get_engine().connect() as connection:
            if sector_id and sector_id.strip().isdigit():
                name = connection.execute(text("""
                    SELECT name FROM dim_industry
                    WHERE industry_id=:id AND scheme_code=:scheme_code AND node_type='sector' AND is_active
                """), {"id": int(sector_id.strip()), "scheme_code": TRADINGVIEW_SCHEME}).scalar_one_or_none()
                if name:
                    sector_id = name
            if industry_id and industry_id.strip().isdigit():
                pair = connection.execute(text("""
                    SELECT sec.name AS sector_name, ind.name AS industry_name
                    FROM dim_industry ind
                    JOIN dim_industry sec ON sec.industry_id=ind.parent_id
                    WHERE ind.industry_id=:id AND ind.scheme_code=:scheme_code AND ind.node_type='industry' AND ind.is_active
                """), {"id": int(industry_id.strip()), "scheme_code": TRADINGVIEW_SCHEME}).mappings().first()
                if pair:
                    industry_id = f"{pair['sector_name']}::{pair['industry_name']}"
    return sector_id, industry_id


@router.get("/analysis")
def analysis(market:str=Query("CN",pattern="^(CN|HKEX)$"),limit:int=Query(20,ge=1,le=100),
             industry_id:str|None=Query(None,max_length=260),sector_id:str|None=Query(None,max_length=120),
             rank:str|None=Query(None,pattern="^(volume|active|volatile|unusual|gainers|losers)$"),
             offset:int=Query(0,ge=0),include_rankings:bool=Query(True),include_heatmap:bool=Query(True)):
 data=snapshot(market)
 sector_id,industry_id=_normalize_analysis_filter(sector_id,industry_id)
 members=[q for q in data["members"] if (industry_id is None or q["industry_id"]==industry_id or q.get("industry")==industry_id)
          and (sector_id is None or (q["parent_id"] or q["industry_id"])==sector_id)]
 members.sort(key=lambda q:q["symbol"])
 rank_coverage=ranking_coverage(data) if include_rankings or rank else {}
 preview_rankings=rankings(data,6) if include_rankings else {}
 if rank:
  selected=rankings(data,offset+limit,(rank,))[rank]
  total=rank_coverage.get(rank,0)
 else:
  selected=members
  total=len(selected)
 caps=sorted((q for q in data["members"] if (q.get("market_cap") or 0)>0),key=lambda q:q["market_cap"],reverse=True) if include_heatmap else []
 return {"data":{**{k:v for k,v in data.items() if k not in ("quotes","members")},
                 "rankings":preview_rankings,"rank_coverage":rank_coverage,
                 "heatmap_members":caps[:50],"market_cap_coverage":len(caps),
                 "page_rows":selected[offset:offset+limit],"total":total,"offset":offset,"limit":limit}}


@router.get("/sectors")
def list_sectors(market:str=Query("CN",pattern="^(CN|HKEX)$")):
    """读取 TradingView 板块目录及最近一个已采集时段的统计快照。"""
    if market!="CN":
        return {"data":[]}
    with get_engine().connect() as connection:
        rows=connection.execute(text("""
            SELECT sector.industry_id AS sector_id,sector.name,sector.source_code,
                   sector.display_order,stats.industry_count,
                   stats.member_count AS stock_count,stats.member_count,stats.matched_stock_count,
                   stats.market_cap,stats.currency,
                   stats.dividend_yield_percent,stats.change_percent,stats.volume,
                   stats.performance_1m_percent AS return_1m,
                   stats.trade_date AS data_trade_date,stats.session_code,
                   stats.data_as_of,stats.computed_at
            FROM dim_industry sector
            LEFT JOIN LATERAL (
                SELECT daily.industry_count,daily.member_count,daily.matched_stock_count,
                       daily.market_cap,daily.currency,daily.dividend_yield_percent,
                       daily.change_percent,daily.volume,daily.performance_1m_percent,
                       daily.trade_date,daily.session_code,
                       daily.data_as_of,daily.computed_at
                FROM fact_industry_daily daily
                WHERE daily.industry_id=sector.industry_id
                  AND daily.source_api LIKE 'https://cn.tradingview.com/markets/stocks-china/sectorandindustry-%'
                ORDER BY daily.trade_date DESC,daily.session_code DESC
                LIMIT 1
            ) stats ON TRUE
            WHERE sector.scheme_code=:scheme_code AND sector.node_type='sector' AND sector.is_active
            ORDER BY sector.display_order NULLS LAST,sector.industry_id
        """),{"scheme_code":TRADINGVIEW_SCHEME}).mappings().all()
    return {"data":[dict(row) for row in rows]}


@router.get("/industries")
def list_industries(market:str=Query("CN",pattern="^(CN|HKEX)$"),
                    sector_id:str|None=Query(None,max_length=120)):
    """按板块读取行业标题和成分数量，支持数值 ID、中文板块名或英文标识，及未选择板块时浏览完整目录。"""
    if market!="CN":
        return {"data":{"sector":None,"industries":[]}}
    with get_engine().connect() as connection:
        resolved_sector_id: int | None = None
        sector=None
        if sector_id is not None and sector_id.strip():
            resolved_sector_id=_resolve_sector_id(connection,sector_id)
            if resolved_sector_id is None:
                raise HTTPException(status_code=404,detail="板块不存在")
            sector_row=connection.execute(text("""
                SELECT node.industry_id AS sector_id,node.name,node.source_code,
                       stats.market_cap,stats.currency,stats.dividend_yield_percent,
                       stats.change_percent,stats.volume,stats.industry_count,
                       stats.member_count,stats.matched_stock_count,
                       stats.trade_date AS data_trade_date,stats.session_code,
                       stats.data_as_of,stats.computed_at
                FROM dim_industry node
                LEFT JOIN LATERAL (
                    SELECT daily.market_cap,daily.currency,daily.dividend_yield_percent,
                           daily.change_percent,daily.volume,daily.industry_count,
                           daily.member_count,daily.matched_stock_count,
                           daily.trade_date,daily.session_code,daily.data_as_of,daily.computed_at
                    FROM fact_industry_daily daily
                    WHERE daily.industry_id=node.industry_id
                      AND daily.source_api LIKE 'https://cn.tradingview.com/markets/stocks-china/sectorandindustry-%'
                    ORDER BY daily.trade_date DESC,daily.session_code DESC
                    LIMIT 1
                ) stats ON TRUE
                WHERE node.industry_id=:sector_id AND node.scheme_code=:scheme_code
                  AND node.node_type='sector' AND node.is_active
            """),{"sector_id":resolved_sector_id,"scheme_code":TRADINGVIEW_SCHEME}).mappings().first()
            if not sector_row:
                raise HTTPException(status_code=404,detail="板块不存在")
            sector=dict(sector_row)
        rows=connection.execute(text("""
            SELECT industry.industry_id,industry.name,industry.source_code,industry.parent_id AS sector_id,
                   sector.name AS sector_name,industry.display_order,sector.display_order AS sector_order,
                   stats.market_cap,stats.currency,stats.dividend_yield_percent,
                   stats.change_percent,stats.volume,stats.member_count AS stock_count,
                   stats.member_count,stats.matched_stock_count,
                   stats.trade_date AS data_trade_date,stats.session_code,
                   stats.data_as_of,stats.computed_at
            FROM dim_industry industry
            JOIN dim_industry sector ON sector.industry_id=industry.parent_id
              AND sector.scheme_code=industry.scheme_code AND sector.node_type='sector' AND sector.is_active
            LEFT JOIN LATERAL (
                SELECT daily.market_cap,daily.currency,daily.dividend_yield_percent,
                       daily.change_percent,daily.volume,daily.member_count,
                       daily.matched_stock_count,daily.trade_date,daily.session_code,
                       daily.data_as_of,daily.computed_at
                FROM fact_industry_daily daily
                WHERE daily.industry_id=industry.industry_id
                  AND daily.source_api LIKE 'https://cn.tradingview.com/markets/stocks-china/sectorandindustry-%'
                ORDER BY daily.trade_date DESC,daily.session_code DESC
                LIMIT 1
            ) stats ON TRUE
            WHERE industry.scheme_code=:scheme_code AND industry.node_type='industry'
              AND industry.is_active AND (CAST(:sector_id AS integer) IS NULL OR industry.parent_id=:sector_id)
            ORDER BY sector.display_order NULLS LAST,industry.display_order NULLS LAST,industry.name
        """),{"scheme_code":TRADINGVIEW_SCHEME,"sector_id":resolved_sector_id}).mappings().all()
    return {"data":{"sector":sector,"industries":[dict(row) for row in rows]}}


@router.get("/industries/{industry_id}/stocks")
def list_industry_stocks(industry_id:str,market:str=Query("CN",pattern="^(CN|HKEX)$"),
                         limit:int=Query(100,ge=1,le=100),offset:int=Query(0,ge=0)):
    """只读取选中行业的股票页，支持数值 ID、「板块::行业」键或行业名称。"""
    if market!="CN":
        raise HTTPException(status_code=404,detail="该分类方案仅覆盖中国大陆股票")
    with get_engine().connect() as connection:
        resolved_industry_id=_resolve_industry_id(connection,industry_id)
        if resolved_industry_id is None:
            raise HTTPException(status_code=404,detail="行业不存在")
        industry=connection.execute(text("""
            SELECT node.industry_id,node.name,node.parent_id AS sector_id,sector.name AS sector_name
            FROM dim_industry node
            JOIN dim_industry sector ON sector.industry_id=node.parent_id
              AND sector.scheme_code=node.scheme_code AND sector.node_type='sector' AND sector.is_active
            WHERE node.industry_id=:industry_id AND node.scheme_code=:scheme_code
              AND node.node_type='industry' AND node.is_active
        """),{"industry_id":resolved_industry_id,"scheme_code":TRADINGVIEW_SCHEME}).mappings().first()
        if not industry:
            raise HTTPException(status_code=404,detail="行业不存在")
        total=connection.execute(text("""
            SELECT COUNT(*)
            FROM rel_instrument_industry membership
            JOIN dim_instrument instrument ON instrument.instrument_id=membership.instrument_id
              AND instrument.is_active AND instrument.market='CN' AND instrument.instrument_type='stock'
            JOIN dim_a_stock stock ON stock.symbol=instrument.symbol AND stock.is_active AND NOT stock.is_delisted
            WHERE membership.scheme_code=:scheme_code AND membership.industry_id=:industry_id
              AND membership.valid_to IS NULL
        """),{"scheme_code":TRADINGVIEW_SCHEME,"industry_id":resolved_industry_id}).scalar_one()
        rows=connection.execute(text("""
            SELECT stock.symbol,stock.code,stock.name,stock.market,stock.currency,
                   stock.sector,
                   quote.price,quote.change_percent,quote.volume,quote.turnover,
                   CASE WHEN quote.low>0 AND quote.high>=quote.low
                        THEN (quote.high-quote.low)/quote.low*100 ELSE NULL END AS volatility,
                   v.market_cap,v.pe_ttm,v.dividend_yield_percent
            FROM rel_instrument_industry membership
            JOIN dim_instrument instrument ON instrument.instrument_id=membership.instrument_id
              AND instrument.is_active AND instrument.market='CN' AND instrument.instrument_type='stock'
            JOIN dim_a_stock stock ON stock.symbol=instrument.symbol AND stock.is_active AND NOT stock.is_delisted
            LEFT JOIN fact_a_stock_quote quote ON quote.symbol=stock.symbol
            LEFT JOIN LATERAL (
                SELECT market_cap,pe_ttm,dividend_yield_percent
                FROM fact_valuation_daily
                WHERE instrument_id=instrument.instrument_id AND currency='CNY'
                ORDER BY trade_date DESC
                LIMIT 1
            ) v ON TRUE
            WHERE membership.scheme_code=:scheme_code AND membership.industry_id=:industry_id
              AND membership.valid_to IS NULL
            ORDER BY v.market_cap DESC NULLS LAST,stock.code
            LIMIT :limit OFFSET :offset
        """),{"scheme_code":TRADINGVIEW_SCHEME,"industry_id":resolved_industry_id,
              "limit":limit,"offset":offset}).mappings().all()
    from app.modules.quotes.market_repository import get_quotes
    from app.modules.quotes.delayed_snapshot_repository import market_rows
    from app.modules.quotes.intraday_repository import shanghai_now
    day,eligible,metadata=market_rows(get_quotes("CN"),"CN",shanghai_now())
    by_symbol={q["symbol"]:q for q in eligible}
    analysis_members={m["symbol"]:m for m in snapshot("CN").get("members",[])}
    items=[]
    for row in rows:
        item=dict(row)
        quote=by_symbol.get(item["symbol"],{})
        member=analysis_members.get(item["symbol"],{})
        for field in ("price","change_percent","volume","turnover"):
            item[field]=quote.get(field)
        low,high=quote.get("low"),quote.get("high")
        item["volatility"]=(high-low)/low*100 if low and high and 0<low<=high else None
        item["relative_volume"]=member.get("relative_volume")
        if item.get("market_cap") is not None:
            item["market_cap"]=float(item["market_cap"])
        if item.get("pe_ttm") is not None:
            item["pe_ttm"]=float(item["pe_ttm"])
        if item.get("dividend_yield_percent") is not None:
            item["dividend_yield_percent"]=float(item["dividend_yield_percent"])
        item["as_of"]=quote.get("as_of")
        items.append(item)
    return {"data":{"industry":dict(industry),"items":items,"total":total,
                    "offset":offset,"limit":limit,"session_date":day.isoformat(),**metadata}}

@router.get("/macro")
def macro():
 with get_engine().connect() as c:
  rows=c.execute(text("""SELECT d.code,d.name,d.unit,d.frequency,d.source_api,o.period_end,o.period_label,o.value,o.fetched_at
     FROM dim_macro_indicator d JOIN fact_macro_observation o USING(code) ORDER BY code,period_end""")).mappings()
  result={}
  for r in rows:
   item=result.setdefault(r["code"],{k:r[k] for k in ("code","name","unit","frequency","source_api")}|{"points":[]})
   item["points"].append({k:r[k] for k in ("period_end","period_label","value","fetched_at")})
 for code,item in result.items():
  group_order=DISPLAY_META.get(code)
  if group_order:
   item["display_group"],item["display_order"]=group_order
 return {"data":list(result.values())}

@router.get("/macro/country")
def macro_country(category:str=Query("gdp",pattern="^(gdp|lbr|prce|hlth|mny|trd|gov|bsnss|cnsm|hse|txs|enrg|clmt)$")):
 data=get_china_economy_detail(category)
 return {"data":data}

@router.get("/news")
def market_news(market:str=Query("CN",pattern="^(CN|HKEX)$")):
 with get_engine().connect() as c:
  rows=c.execute(text("""SELECT a.article_id,a.title,a.canonical_url,a.published_at,s.source_name FROM fact_news_article a
   JOIN dim_news_source s USING(source_id) WHERE s.market_scope IN (:market,'BOTH') AND a.published_at<=now() ORDER BY a.published_at DESC NULLS LAST LIMIT 12"""),{"market":"HK" if market=="HKEX" else "CN"}).mappings().all()
 return {"data":[dict(r) for r in rows]}

@router.get("/indices/{symbol}/constituents")
def index_constituents(symbol: str, include_quotes: bool = False):
    """详情页允许展示较早的已完成统计，前端分别标明日期。"""
    if symbol.upper() in RETIRED_INDICES:
        raise HTTPException(404, "指数已下线")
    from app.modules.classification.index_detail import index_detail, priced_members
    from app.modules.quotes.trading_calendar import completed_daily_date
    from app.modules.quotes.intraday_repository import shanghai_now

    now = shanghai_now()
    day = completed_daily_date(symbol, now)
    detail = index_detail(symbol, day)
    if include_quotes:
        from app.modules.instruments.logos import with_local_logos

        detail["members"] = with_local_logos(priced_members(detail, day, now))
    return {"data": detail}


@router.get("/index-breadth")
def index_breadth(market:str=Query("CN",pattern="^(CN|HKEX)$")):
 from app.modules.quotes.trading_calendar import completed_daily_date
 from app.modules.quotes.intraday_repository import shanghai_now
 day=completed_daily_date("HKEX:00700" if market=="HKEX" else "SSE:600519",shanghai_now())
 with get_engine().connect() as c:
  rows=c.execute(text("""SELECT index_symbol,payload,computed_at FROM fact_index_breadth_daily
    WHERE trade_date=:day AND (index_symbol LIKE 'HKEX:%')=:hk ORDER BY index_symbol"""),dict(day=day,hk=market=="HKEX")).mappings().all()
 return {"data":[dict(r) for r in rows if r["index_symbol"] not in RETIRED_INDICES],"session_date":day.isoformat()}
