"""Read-only finance, technical and RSSHub news APIs backed by existing PostgreSQL tables."""
from __future__ import annotations
from datetime import datetime,timezone
from typing import Literal
from fastapi import APIRouter, HTTPException, Query, Request
from app.modules.instruments.codes import RETIRED_INDICES
from fastapi.encoders import jsonable_encoder
from sqlalchemy import func, select
from app.platform.database import get_session_factory
from app.modules.instruments.instrument_model import InstrumentDimension
from app.modules.fundamentals.models import DailyValuation, FinancialReport, FinancialMetricValue, FinancialMetricDefinition
from app.modules.news.models import NewsArticle, NewsSource, NewsInstrumentRelation
from app.modules.fundamentals.extensions import CompanyProfile, ShareholderHolding
from app.modules.technical.models import TechnicalIndicator, TechnicalRating
from app.modules.instruments.listing_model import SecurityListing
from app.modules.fundamentals.dividend_model import DividendEvent
from app.modules.fundamentals.report_calendar import recent_reports
from app.modules.instruments.listing_calendar import recent_listings

router=APIRouter(prefix="/api/v1",tags=["business-data"])


@router.get("/market/listing-calendar")
def listing_calendar(market: str = Query("CN", pattern="^(CN|HKEX)$"), limit: int = Query(12, ge=1, le=50)):
    """按地区读取最近上市记录，不推断未来上市计划。"""
    return {"status": "success", "data": recent_listings(market, limit)}


@router.get("/market/report-calendar")
def report_calendar(market: str = Query("CN", pattern="^(CN|HKEX)$"), limit: int = Query(12, ge=1, le=50)):
    """返回已披露的财报，未提供的预估值不做推算。"""
    return {"status": "success", "data": recent_reports(market, limit)}

def _dict(model):
    return jsonable_encoder({c.name:getattr(model,c.name) for c in model.__table__.columns}) if model else None

def _stock(session,code):
    code=code.strip().upper()
    row=session.execute(select(InstrumentDimension).where(
        InstrumentDimension.symbol==code,InstrumentDimension.instrument_type=="stock")).scalar_one_or_none()
    if row is None:raise HTTPException(status_code=404,detail="stock not found")
    return row

def _news_cutoff(as_of):
    """校验查询截止时间，禁止提前读取未发布的行情。"""
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    try:
        cutoff = datetime.fromisoformat(as_of) if as_of is not None else now
        if cutoff.tzinfo is None or cutoff > now or cutoff.year < 2010:
            raise ValueError
    except ValueError:
        raise HTTPException(422, "请提供带时区且不晚于当前时间的有效日期")
    return cutoff.astimezone(timezone.utc)


@router.get("/stocks/{code}/sentiment")
def stock_sentiment(code: str, as_of: str | None = None):
    """规则统计不调用模型 API。"""
    from app.modules.news.stock_sentiment import analyze

    with get_session_factory()() as session:
        return analyze(session, _stock(session, code), _news_cutoff(as_of))


@router.get("/stocks/{code}/events/{event_id}/similar")
def stock_event_analysis(code: str, event_id: str, as_of: str | None = None):
    """先核实事件归属，释放连接再调用模型 API。"""
    from app.adapters.news_models import ModelUnavailable
    from app.modules.news.event_agent import analyze_event
    from app.modules.news.stock_sentiment import read_events, read_memory
    from app.modules.quotes.event_returns import event_market

    cutoff = _news_cutoff(as_of)
    with get_session_factory()() as session:
        stock = _stock(session, code)
        name, symbol = stock.name, stock.symbol
        events, _ = read_events(session, stock, cutoff)
        target = next((e for e in events if e["id"] == event_id), None)
        if not target:
            raise HTTPException(404, "该证券在截止时间内没有此事件")
        memory = read_memory(session, stock, target, cutoff)
    try:
        result = analyze_event(name, target, events, cutoff=cutoff, memory=memory)
    except BlockingIOError:
        raise HTTPException(429, "事件分析请求较多，请稍后重试")
    except ModelUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    with get_session_factory()() as session:
        matches = result["history"] + [event for group in result["memory"] for event in group["matches"]]
        result["market"] = event_market(session, symbol, cutoff, matches)
    return dict(result, symbol=symbol, as_of=cutoff)


@router.post("/stocks/{code}/events/{event_id}/web-search")
def stock_event_web_search(code: str, event_id: str, request: Request):
    """按用户操作联网补查当前事件，保留外部搜索时间。"""
    from app.entrypoints.api.local_settings import guard
    from app.adapters.web_search import SearchError, web_search
    from app.modules.news.stock_sentiment import read_events

    guard(request, mutation=True)
    with get_session_factory()() as session:
        stock = _stock(session, code)
        events, _ = read_events(session, stock, datetime.now(timezone.utc))
        target = next((event for event in events if event["id"] == event_id), None)
        if target is None:
            raise HTTPException(404, "未找到该证券的新闻事件")
        query = f"{stock.name} {target['title']}"[:300]
    try:
        return web_search(query, "news")
    except SearchError as exc:
        raise HTTPException(502, str(exc)) from None


@router.get("/stocks/{code}/events/{event_id}/connections")
def stock_event_connections(code: str, event_id: str, as_of: str | None = None):
    """根据已入库的新闻关联读取公司及其历史交易证据。"""
    from app.modules.news.event_connections import connections
    from app.modules.news.stock_sentiment import read_events

    cutoff = _news_cutoff(as_of)
    with get_session_factory()() as session:
        stock = _stock(session, code)
        events, _ = read_events(session, stock, cutoff)
        target = next((event for event in events if event["id"] == event_id), None)
        if target is None:
            raise HTTPException(404, "该证券在截止时间内没有此事件")
        return connections(session, stock, target, cutoff)


@router.get("/stocks/{code}/research/{section}")
def stock_research(code: str, section: Literal["analyst-ratings", "eps-estimates", "employees", "employee-history", "filings", "segments"]):
    """先校验证券身份，释放数据库连接后独立读取指定栏目。"""
    from app.modules.fundamentals.research import research

    with get_session_factory()() as session:
        symbol = _stock(session, code).symbol
    return research(symbol, section)


@router.get("/stocks/{code}/fundamentals")
def fundamentals(code:str):
    with get_session_factory()() as s:
        stock=_stock(s,code)
        profile=s.get(CompanyProfile,stock.instrument_id)
        valuation=s.execute(select(DailyValuation).where(
            DailyValuation.instrument_id==stock.instrument_id)
            .order_by(DailyValuation.trade_date.desc()).limit(1)).scalar_one_or_none()
        report=s.execute(select(FinancialReport).where(
            FinancialReport.instrument_id==stock.instrument_id)
            .order_by(FinancialReport.report_period.desc()).limit(1)).scalar_one_or_none()
        metrics=[]
        if report:
            # Merge different financial statements on the same report date, keeping source provenance.
            rows=s.execute(select(FinancialMetricValue,FinancialMetricDefinition,FinancialReport)
                .join(FinancialMetricDefinition,FinancialMetricValue.metric_code==FinancialMetricDefinition.metric_code)
                .join(FinancialReport,FinancialMetricValue.report_id==FinancialReport.report_id)
                .where(FinancialReport.instrument_id==stock.instrument_id,
                       FinancialReport.report_period==report.report_period)).all()
            unique={}
            for v,d,source_report in rows:
                unique.setdefault(d.metric_code,{
                    "code":d.metric_code,"name":d.metric_name,
                    "value":float(v.metric_value),"unit":v.reported_unit,
                    "currency":v.reported_currency,"source_field":v.source_label,
                    "source":source_report.source,
                })
            metrics=list(unique.values())
        return {
            "symbol":stock.symbol,"market":stock.market,"exchange":stock.symbol.split(":")[0],
            "security_kind":stock.security_kind,"currency":stock.currency,
            "data_mode":"stored",
            "profile":_dict(profile),"valuation":_dict(valuation),
            "latest_report":_dict(report),
            "metrics":metrics,
        }

@router.get("/stocks/{code}/risk-statistics")
def risk_statistics_endpoint(code:str):
    with get_session_factory()() as s:
        stock=_stock(s,code)
    from app.modules.quotes.statistics import risk_statistics
    return risk_statistics(stock.symbol)

@router.get("/stocks/{code}/financials")
def financials(code:str,limit:int=Query(12,ge=1,le=40)):
    with get_session_factory()() as s:
        stock=_stock(s,code)
        # Multiple AKShare endpoints can describe the same reporting period.
        # Group by period, rather than showing 2-3 duplicate "reports" to users.
        all_reports=s.execute(select(FinancialReport).where(
            FinancialReport.instrument_id==stock.instrument_id)
            .order_by(FinancialReport.report_period.desc(),FinancialReport.report_id.desc())
            .limit(min(limit*8,320))).scalars().all()
        grouped={}
        for report in all_reports:
            grouped.setdefault(report.report_period,[]).append(report)
        output=[]
        for period,reports in list(grouped.items())[:limit]:
            # Reporting-period metadata has the most precise fiscal period type.
            def priority(r):
                return (2 if r.source.endswith("_period") else
                        1 if "stock_financial_hk_analysis_indicator" in r.source else 0)
            reports=sorted(reports,key=priority,reverse=True)
            primary=reports[0]
            combined={}
            for report in reports:
                values=s.execute(select(FinancialMetricValue).where(
                    FinancialMetricValue.report_id==report.report_id)).scalars().all()
                for v in values:
                    combined.setdefault(v.metric_code,{
                        "value":float(v.metric_value),"unit":v.reported_unit,
                        "currency":v.reported_currency,"source":report.source,
                    })
            output.append({
                "report":_dict(primary),
                "sources":[r.source for r in reports],
                "metrics":combined,
            })
        return {"symbol":stock.symbol,"data_mode":"stored",
            "reports":output,"count":len(output)}

@router.get("/stocks/{code}/shareholders")
def shareholders(code:str,limit:int=Query(20,ge=1,le=200)):
    with get_session_factory()() as s:
        stock=_stock(s,code)
        items=s.execute(select(ShareholderHolding).where(
            ShareholderHolding.instrument_id==stock.instrument_id)
            .order_by(ShareholderHolding.report_date.desc(),ShareholderHolding.holding_percent.desc().nullslast())
            .limit(limit)).scalars().all()
        return {"symbol":stock.symbol,"data_mode":"stored" if items else "unavailable",
            "coverage_note":None if items else "港股完整股东名册暂无可验证的自动化数据源" if stock.market=="HK" else "该股票尚未采集到指定报告期的股东记录",
            "items":[_dict(x) for x in items]}

@router.get("/stocks/{code}/technical-rating")
def technical_rating(code:str,interval:str="1D",adjust:str="none"):
    if interval not in ("1D","1W","1M","1Y") or adjust not in ("none","qfq","hfq"):
        raise HTTPException(status_code=422,detail="invalid interval/adjust")
    with get_session_factory()() as s:
        stock=_stock(s,code)
        r=s.execute(select(TechnicalRating).where(
            TechnicalRating.instrument_id==stock.instrument_id,
            TechnicalRating.interval==interval,TechnicalRating.adjust_mode==adjust)
            .order_by(TechnicalRating.as_of.desc()).limit(1)).scalar_one_or_none()
        if not r:return {"symbol":stock.symbol,"interval":interval,"adjust":adjust,"data_mode":"unavailable","rating":None}
        return {"symbol":stock.symbol,"interval":interval,"adjust":adjust,"data_mode":"stored",
            "rating":_dict(r)}

@router.get("/stocks/{code}/indicators")
def indicators(code:str,interval:str="1D",adjust:str="none"):
    if interval not in ("1D","1W","1M","1Y") or adjust not in ("none","qfq","hfq"):
        raise HTTPException(status_code=422,detail="invalid interval/adjust")
    with get_session_factory()() as s:
        stock=_stock(s,code)
        rows=s.execute(select(TechnicalIndicator).where(
            TechnicalIndicator.instrument_id==stock.instrument_id,
            TechnicalIndicator.interval==interval,TechnicalIndicator.adjust_mode==adjust)
            .order_by(TechnicalIndicator.as_of.desc(),TechnicalIndicator.indicator_code)
            .limit(500)).scalars().all()
        if not rows:return {"symbol":stock.symbol,"data_mode":"unavailable","items":[]}
        latest=max(x.as_of for x in rows)
        return {"symbol":stock.symbol,"interval":interval,"as_of":latest.isoformat(),
            "data_mode":"stored","items":[_dict(x) for x in rows if x.as_of==latest]}

@router.get("/news/sources")
def news_sources():
    with get_session_factory()() as s:
        sources=s.execute(select(NewsSource).order_by(NewsSource.source_name)).scalars().all()
        return {"sources":[_dict(x) for x in sources]}

@router.get("/news/articles")
def news_articles(limit: int = Query(100, ge=1, le=300),
                  before: int | None = Query(None, ge=1, le=9223372036854775807)):
    """以已展示的最后一篇文章为界，继续读取更早的新闻。"""
    return stored_news_payload(limit, before=before) or {
        "source": "postgresql", "data_mode": "stored", "items": [], "count": 0, "has_more": False,
    }


@router.get("/news/articles/{article_id}")
def news_article(article_id: int):
    """分享链接可独立读取已发布的文章。"""
    if 0 < article_id <= 9223372036854775807:
        payload = stored_news_payload(1, article_id=article_id)
        if payload:
            return {"item": payload["items"][0]}
    raise HTTPException(status_code=404, detail="未找到新闻")

@router.get("/stocks/{code}/news")
def stock_news(code: str, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
               article_id: int | None = Query(None, ge=1, le=9223372036854775807)):
    """在关联证券范围内分页，支持通过稳定文章编号打开或刷新详情。"""
    return stored_news_payload(page_size, code, (page - 1) * page_size, article_id)


@router.get("/stocks/{code}/news/{article_id}")
def stock_news_article(code: str, article_id: int):
    """要求文章与当前证券存在关联，分享地址不可跨股票串稿。"""
    if not 0 < article_id <= 9223372036854775807:
        raise HTTPException(status_code=404, detail="该股票没有这篇新闻")
    payload = stored_news_payload(1, code, article_id=article_id)
    if not payload["items"]:
        raise HTTPException(status_code=404, detail="该股票没有这篇新闻")
    return {"symbol": payload["symbol"], "item": payload["items"][0]}


@router.get("/indices/{symbol}/news")
def index_news(symbol: str, limit: int = Query(60, ge=1, le=100)):
    """按指数筛选，保留原文时间及来源。"""
    if symbol.upper() in RETIRED_INDICES:
        raise HTTPException(404, "指数已下线")
    return stored_news_payload(limit=limit, index_symbol=symbol.upper()) or {"items": []}


def stored_news_payload(limit=100, code=None, offset=0, article_id=None, index_symbol=None, before=None):
    with get_session_factory()() as s:
        pagination = {}
        query = select(NewsArticle, NewsSource).join(NewsSource, NewsArticle.source_id == NewsSource.source_id)
        if index_symbol is not None:
            from app.modules.news.index_news import for_index
            query = for_index(s, query, index_symbol)
            if query is None:
                return {"items": []}
        if code is not None:
            stock = _stock(s, code)
            # 先限定新闻所属证券，再排序和分页，保留较早的关联文章。
            query = query.join(NewsInstrumentRelation, NewsInstrumentRelation.article_id == NewsArticle.article_id).where(
                NewsInstrumentRelation.instrument_id == stock.instrument_id)
            if article_id is not None:
                query = query.where(NewsArticle.article_id == article_id)
            total = s.scalar(select(func.count()).select_from(query.subquery()))
            pagination = {"symbol": stock.symbol, "name": stock.name, "total": total,
                          "page": offset // limit + 1, "page_size": limit, "has_more": offset + limit < total}
            if offset >= total:
                return {**pagination, "source": "postgresql", "data_mode": "stored", "count": 0, "items": []}
        global_feed = code is None and index_symbol is None
        if global_feed:
            # 同一秒可发布多篇文章，联合排序键保证翻页时既不重复也不漏稿。
            from sqlalchemy import tuple_
            query = query.where(NewsArticle.published_at <= func.now())
            if article_id is not None:
                query = query.where(NewsArticle.article_id == article_id)
            if before is not None:
                anchor = s.scalar(select(NewsArticle.published_at).where(
                    NewsArticle.article_id == before, NewsArticle.published_at <= func.now()))
                if anchor is None:
                    raise HTTPException(status_code=404, detail="新闻分页位置失效")
                query = query.where(tuple_(NewsArticle.published_at, NewsArticle.article_id) < (anchor, before))
        articles=s.execute(query
            .order_by(NewsArticle.published_at.desc().nullslast(),NewsArticle.article_id.desc())
            .offset(offset).limit(limit + 1 if global_feed else limit)).all()
        if global_feed:
            pagination["has_more"] = len(articles) > limit
            articles = articles[:limit]
        if not articles:
            if code is None:
                return None
            return {**pagination, "source": "postgresql", "data_mode": "stored", "count": 0, "items": []}
        ids=[a.article_id for a,_ in articles]
        related=s.execute(select(NewsInstrumentRelation.article_id,
            InstrumentDimension.symbol,InstrumentDimension.name)
            .join(InstrumentDimension,NewsInstrumentRelation.instrument_id==InstrumentDimension.instrument_id)
            .where(NewsInstrumentRelation.article_id.in_(ids))).all()
        # 同一只股票可能关联多篇新闻，统一查询本地文件，缺图保留证券信息。
        from app.modules.instruments.logos import local_logo_urls

        logos = local_logo_urls([symbol for _, symbol, _ in related])
        symbols={}
        for aid,code,name in related:
            symbols.setdefault(aid,[]).append({"code":code,"name":name,"logo_url":logos.get(code)})
        news=[]
        for a,source in articles:
            dup_sources = a.duplicate_sources if isinstance(a.duplicate_sources, list) else []
            news.append({
                "id":f"rss-{a.article_id}","title":a.title,
                "published_at":a.published_at.isoformat() if a.published_at else None,
                "publisher":source.source_name,"url":a.canonical_url,
                "summary":a.summary,"headline_only":not bool(a.summary),
                "symbols":symbols.get(a.article_id,[]),
                "source_code":source.source_code,
                "publication_precision":"date" if source.source_code=="eastmoney_notices" else "timestamp" if a.published_at else "unknown",
                "fetched_at":a.fetched_at.isoformat(),
                "market":source.market_scope.lower(),
                "duplicate_count":len(dup_sources) if dup_sources else 0,
                "duplicate_sources":dup_sources,
            })
        as_of=next((a.published_at.isoformat() for a,_ in articles if a.published_at),None)
        fetched=max(a.fetched_at for a,_ in articles).isoformat()
        return {
            **pagination,
            "source":"postgresql","data_mode":"stored","provider":"本地新闻库",
            "as_of":as_of,"fetched_at":fetched,
            "count":len(news),"items":news,
        }

@router.get("/stocks/{code}/listing")
def listing(code:str):
    with get_session_factory()() as s:
        stock=_stock(s,code)
        meta=s.get(SecurityListing,stock.instrument_id)
        return {"symbol":stock.symbol,"data_mode":"stored" if meta else "unavailable",
            "listing":_dict(meta)}

@router.get("/stocks/{code}/dividends")
def dividends(code:str,limit:int=Query(40,ge=1,le=100)):
    with get_session_factory()() as s:
        stock=_stock(s,code)
        items=s.execute(select(DividendEvent).where(
            DividendEvent.instrument_id==stock.instrument_id)
            .order_by(DividendEvent.ex_date.desc().nullslast(),
                      DividendEvent.announced_on.desc().nullslast()).limit(limit)).scalars().all()
        return {"symbol":stock.symbol,"data_mode":"stored" if items else "unavailable",
            "items":[_dict(x) for x in items],"count":len(items)}

@router.get("/stocks/{code}/valuation-history")
def valuation_history(code:str,limit:int=Query(360,ge=1,le=1500)):
    with get_session_factory()() as s:
        stock=_stock(s,code)
        records=s.execute(select(DailyValuation).where(
            DailyValuation.instrument_id==stock.instrument_id)
            .order_by(DailyValuation.trade_date.desc()).limit(limit)).scalars().all()
        records=list(reversed(records))
        return {
            "symbol":stock.symbol,"quote_currency":stock.currency,
            "data_mode":"stored" if records else "unavailable",
            "count":len(records),"items":[_dict(v) for v in records],
        }

@router.get("/stocks/{code}/financial-trends")
def financial_trends(code:str,periods:int=Query(8,ge=2,le=20)):
    """Period-normalized financial series. Quarter and interim figures remain YTD."""
    with get_session_factory()() as s:
        stock=_stock(s,code)
        periods_found=s.execute(select(FinancialReport.report_period).where(
            FinancialReport.instrument_id==stock.instrument_id)
            .distinct().order_by(FinancialReport.report_period.desc()).limit(periods)).scalars().all()
        if not periods_found:
            return {"symbol":stock.symbol,"data_mode":"unavailable","periods":[],"ttm":None}
        rows=s.execute(select(FinancialReport,FinancialMetricValue).join(
            FinancialMetricValue,FinancialMetricValue.report_id==FinancialReport.report_id).where(
            FinancialReport.instrument_id==stock.instrument_id,
            FinancialReport.report_period.in_(periods_found)
        ).order_by(FinancialReport.report_period.desc(),FinancialReport.source)).all()
        prior={
            "AKShare:stock_financial_abstract":0,
            "AKShare:stock_financial_hk_analysis_indicator_em_period":-1,
            "AKShare:stock_financial_hk_analysis_indicator_em":0,
            "AKShare:stock_lrb_em":1,
            "AKShare:stock_xjll_em":1,
            "AKShare:stock_zcfz_bj_em":2,
        }
        grouped={day:{"period":day.isoformat(),"metrics":{},"sources":set(),
                      "report_types":set()} for day in periods_found}
        winners={}
        for report,metric in rows:
            key=report.report_period
            bucket=grouped[key]
            bucket["sources"].add(report.source)
            bucket["report_types"].add(report.report_type)
            priority=(prior.get(report.source,3),report.source)
            current=winners.get((key,metric.metric_code))
            if current is None or priority<current:
                winners[(key,metric.metric_code)]=priority
                bucket["metrics"][metric.metric_code]={
                    "value":float(metric.metric_value),"currency":metric.reported_currency,
                    "unit":metric.reported_unit,"source":report.source,
                    "report_type":report.report_type,
                }
        series=[]
        for day in sorted(grouped):
            item=grouped[day]
            item["sources"]=sorted(item["sources"])
            item["report_types"]=sorted(item["report_types"])
            item["cumulative_ytd"]=not all("annual" in kind for kind in item["report_types"])
            series.append(item)
        # TTM only for calendar-year A-shares and only when three actual reported periods exist.
        latest=max(periods_found)
        ttm=None
        if stock.market=="CN" and latest.month in (3,6,9) and latest.year>1:
            from datetime import date
            prev_fy=date(latest.year-1,12,31)
            prev_same=date(latest.year-1,latest.month,latest.day)
            lookup={day:grouped.get(day) for day in (latest,prev_fy,prev_same)}
            if all(lookup.values()):
                calculated={}
                for metric_name in ("revenue","net_profit","operating_cash_flow"):
                    points=[lookup[day]["metrics"].get(metric_name) for day in (latest,prev_fy,prev_same)]
                    if any(point is None or point["currency"]!="CNY" for point in points):
                        continue
                    calculated[metric_name]=round(points[0]["value"]+points[1]["value"]-points[2]["value"],2)
                if calculated:
                    ttm={"as_of":latest.isoformat(),"currency":"CNY","method":"latest_ytd + previous_fy - previous_same_ytd",
                         "metrics":calculated}
        return {"symbol":stock.symbol,"market":stock.market,
            "data_mode":"stored","count":len(series),"periods":series,"ttm":ttm}
