"""Low-rate, resumable historical announcement and stock-news collection."""
from __future__ import annotations

import argparse
import logging
import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select, func, text

from app.modules.news.collector import normalize_direct, persist_articles, normalize_url
from app.modules.quotes.sync import _tracked_symbols
from app.platform.collector_lock import collector_lock
from app.platform.database import get_session_factory
from app.adapters.akshare.business import fetch
from app.platform.sync_log_model import SyncLog
from app.modules.instruments.exchange_models import AStockDimension, HKStockDimension
from app.modules.instruments.instrument_model import InstrumentDimension
from app.modules.news.models import NewsArticle, NewsInstrumentRelation, NewsSource
from sqlalchemy.dialects.postgresql import insert as pg_insert
from app.platform.sync_log import log_sync

SHANGHAI = ZoneInfo("Asia/Shanghai")
LOCK_KEY = 734120261117
LOGGER = logging.getLogger(__name__)


def announcement_articles(rows, day):
    normalized = []
    for row in rows:
        if str(row.get("公告日期"))[:10] != day.isoformat():
            continue
        normalized.append({
            "标题": row.get("公告标题"), "链接": row.get("网址"),
            "摘要": f"公告日期：{day.isoformat()}（来源仅提供日期，无具体发布时间）；公告类型：{row.get('公告类型') or '未注明'}",
            # Date-only convention explicitly disclosed in summary; never claim minute precision.
            "发布时间": day.isoformat()+"T00:00:00+08:00",
        })
    return normalize_direct(normalized, max_items=len(normalized))


def stock_articles(rows):
    return normalize_direct([{
        "标题":r.get("新闻标题"), "摘要":r.get("新闻内容"),
        "链接":r.get("新闻链接"), "发布时间":r.get("发布时间")
    } for r in rows], max_items=len(rows))


def candidate(prefix, keys, retry_after, refresh_after=None):
    """Use committed sync logs as cursor; never repeat a completed archive day."""
    now = datetime.now(timezone.utc)
    with get_session_factory()() as session:
        records = session.execute(select(SyncLog.category, SyncLog.status,
                                  SyncLog.completed_at).where(
            SyncLog.category.like(prefix+":%")).distinct(SyncLog.category).order_by(SyncLog.category,SyncLog.completed_at.desc())).all()
    last = {}
    for category,status,at in records:
        last.setdefault(category[len(prefix)+1:], (status,at))
    for key in keys:
        previous = last.get(key)
        if previous is None:
            return key
        status,at = previous
        if status == "success":
            if refresh_after is not None and now-at >= refresh_after:
                return key
        elif now-at >= retry_after:
            return key
    return None


def record(category, started, status, count, message):
    log_sync(category,status,started,datetime.now(timezone.utc),count,message)
    print(category,status,count,message,flush=True)


def notice_code(url):
    """Only trust the publisher's explicit /notices/detail/<code>/ path."""
    from urllib.parse import urlsplit
    u=urlsplit(url or "")
    if u.hostname!="data.eastmoney.com":return None
    m=re.fullmatch(r"/notices/detail/([0-9]{6})/AN[0-9]+\.html",u.path)
    return m.group(1) if m else None


def notice_links(articles,by_code):
    result={}
    for article in articles:
        code=notice_code(article["canonical_url"])
        candidates=by_code.get(code,[])
        if len(candidates)==1:
            result[article["dedupe_key"]]=[(candidates[0],"notice_code","公告原文证券代码："+code)]
    return result


def stock_links(articles,symbol,name):
    """Search keyword alone is not proof. Require name or exchange-qualified code."""
    prefix,code=symbol.split(":",1)
    suffix={"SSE":"SH","SZSE":"SZ","BSE":"BJ","HKEX":"HK"}.get(prefix)
    pattern=rf"(?<![0-9A-Za-z]){re.escape(code)}\.{suffix}(?![A-Za-z0-9])" if suffix else None
    result={}
    for article in articles:
        combined=article["title"]+" "+(article.get("summary") or "")
        evidence=None
        if pattern and re.search(pattern,combined,re.I):evidence="原文出现交易所证券代码："+code+"."+suffix
        elif name and len(name)>=3 and name in (article["title"] if len(name)==3 else combined):evidence="原文出现证券名称："+name
        if evidence:result[article["dedupe_key"]]=[(symbol,"stock_search_evidence",evidence)]
    return result


def active_code_map():
    with get_session_factory()() as session:
        rows=session.scalars(
            select(AStockDimension.symbol).where(
                AStockDimension.is_active.is_(True),
                AStockDimension.is_delisted.is_(False),
            )
        ).all()
    result=defaultdict(list)
    for symbol in rows:result[symbol.split(":",1)[1]].append(symbol)
    return result


def repair_notice_links(limit=500):
    """Repair already stored announcements without fetching or altering dates."""
    mapping=active_code_map()
    with get_session_factory()() as session,session.begin():
        session.execute(text("SET LOCAL lock_timeout='5s'"))
        session.execute(text("SET LOCAL statement_timeout='30s'"))
        session.execute(text("SELECT pg_advisory_xact_lock(734120261112)"))
        # Keyset checkpoint is durable in sync_log; scan every existing notice once.
        checkpoint=session.scalar(select(SyncLog.message).where(SyncLog.category=="news_notice_relink",
            SyncLog.status=="success").order_by(SyncLog.completed_at.desc()).limit(1))
        after=int(checkpoint.split("=",1)[1]) if checkpoint and checkpoint.startswith("cursor=") else 0
        rows=session.execute(select(NewsArticle.article_id,NewsArticle.canonical_url).join(NewsSource,
            NewsSource.source_id==NewsArticle.source_id).where(NewsSource.source_code=="eastmoney_notices",
            NewsArticle.article_id>after).order_by(NewsArticle.article_id).limit(limit)).all()
        symbols={v[0] for v in mapping.values() if len(v)==1}
        ids=dict(session.execute(select(InstrumentDimension.symbol,InstrumentDimension.instrument_id).where(
            InstrumentDimension.symbol.in_(symbols),InstrumentDimension.instrument_type=="stock")).all())
        count=0
        for aid,url in rows:
            code=notice_code(url);candidates=mapping.get(code,[])
            if len(candidates)!=1 or candidates[0] not in ids:continue
            stmt=pg_insert(NewsInstrumentRelation).values(article_id=aid,instrument_id=ids[candidates[0]],
                relevance_score="1.0",relation_method="notice_code",evidence="公告原文证券代码："+code)
            stmt=stmt.on_conflict_do_update(index_elements=["article_id","instrument_id"],
                set_={"relevance_score":stmt.excluded.relevance_score,"relation_method":stmt.excluded.relation_method,
                "evidence":stmt.excluded.evidence},where=NewsInstrumentRelation.relevance_score<stmt.excluded.relevance_score)
            count+=int(session.execute(stmt.returning(NewsInstrumentRelation.article_id)).scalar_one_or_none() is not None)
        if rows:
            now=datetime.now(timezone.utc)
            session.add(SyncLog(category="news_notice_relink",status="success",started_at=now,completed_at=now,
                row_count=count,message=f"cursor={rows[-1][0]}"))
    print("notice_relink",len(rows),count,flush=True)
    return len(rows),count


def announcements(days=90):
    today = datetime.now(SHANGHAI).date()
    keys = [(today-timedelta(days=i)).isoformat() for i in range(1,days+1)]
    key = candidate("news_archive_notice",keys,timedelta(hours=24))
    if not key:
        return
    started = datetime.now(timezone.utc)
    category = "news_archive_notice:"+key
    total = 0
    try:
        rows = fetch("stock_notice_report", {"symbol":"全部","date":key.replace("-","")},timeout=120)
        articles = announcement_articles(rows,date.fromisoformat(key))
        if not articles:
            # An empty response is not proof that all announcements were retrieved.
            record(category,started,"empty",0,"source returned no verifiable announcements")
            return
        by_code=active_code_map()
        for offset in range(0,len(articles),100):
            result = persist_articles("eastmoney_notices","东方财富历史公司公告","CN",
                "https://data.eastmoney.com/notices/hsa/5.html","AKShare",articles[offset:offset+100],
                verified_links=notice_links(articles[offset:offset+100],by_code))
            total += result["articles"]
        record(category,started,"success",total,f"seen={len(articles)}; publication precision=date")
    except Exception as exc:
        record(category,started,"partial" if total else "failed",total,type(exc).__name__+": "+str(exc)[:180])


def stock_news(market="CN",symbol=None):
    model=HKStockDimension if market=="HK" else AStockDimension
    with get_session_factory()() as session:
        rows=session.execute(
            select(model.symbol,model.name).where(
                model.is_active.is_(True),
                model.is_delisted.is_(False),
            )
        ).all()
        names=dict(rows)
        counts=dict(session.execute(select(InstrumentDimension.symbol,func.count(NewsInstrumentRelation.article_id))
            .join(NewsInstrumentRelation,NewsInstrumentRelation.instrument_id==InstrumentDimension.instrument_id)
            .where(InstrumentDimension.symbol.in_(names)).group_by(InstrumentDimension.symbol)).all())
    tracked=set(_tracked_symbols())
    symbols=sorted(names,key=lambda x:(x not in tracked,counts.get(x,0),x))
    prefix="news_stock_v2"
    symbol=symbol or candidate(prefix,symbols,timedelta(hours=12),timedelta(days=14))
    if not symbol or symbol not in names:return
    started=datetime.now(timezone.utc)
    category=prefix+":"+symbol
    try:
        rows=fetch("stock_news_em",{"symbol":symbol.split(":",1)[1]},timeout=35)
        articles=stock_articles(rows)
        links=stock_links(articles,symbol,names[symbol])
        # Reject unrelated search hits; only source-supported associations get ingested.
        articles=[a for a in articles if a["dedupe_key"] in links]
        if not articles:
            record(category,started,"empty",0,"no verified related search results")
            return
        result=persist_articles("eastmoney_stock_news_hk" if market=="HK" else "eastmoney_stock_news",
            "东方财富港股个股新闻" if market=="HK" else "东方财富个股新闻",market,
            "https://so.eastmoney.com/news","AKShare",articles,verified_links=links)
        record(category,started,"success",result["articles"],
            f"seen={len(rows)}; verified={len(articles)}; links={result['stock_links_added']}; recent search results only")
    except Exception as exc:
        record(category,started,"failed",0,type(exc).__name__+": "+str(exc)[:180])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days",type=int,default=90)
    parser.add_argument("--schedule",action="store_true")
    parser.add_argument("--symbol",help="one explicit exchange-qualified security")
    parser.add_argument("--repair-only",action="store_true")
    args=parser.parse_args()
    if not 1<=args.days<=365:
        parser.error("days must be 1..365")
    with collector_lock(LOCK_KEY) as acquired:
        if not acquired:
            print("News archive already running",flush=True)
            return 1
        if args.repair_only:
            repair_notice_links()
            return 0
        if args.symbol:
            stock_news("HK" if args.symbol.startswith("HKEX:") else "CN",args.symbol)
            return 0
        if not args.schedule:
            repair_notice_links()
            announcements(args.days)
            stock_news("CN")
            stock_news("HK")
            return 0
        from apscheduler.schedulers.blocking import BlockingScheduler
        from apscheduler.executors.pool import ThreadPoolExecutor
        scheduler=BlockingScheduler(timezone="Asia/Shanghai",executors={"default":ThreadPoolExecutor(1)})
        now=datetime.now(timezone.utc)
        scheduler.add_job(announcements,"interval",minutes=15,args=[args.days],id="notice-archive",
            max_instances=1,coalesce=True,misfire_grace_time=300,next_run_time=now+timedelta(seconds=1))
        scheduler.add_job(stock_news,"interval",minutes=3,args=["CN"],id="cn-stock-news-archive",
            max_instances=1,coalesce=True,misfire_grace_time=60,next_run_time=now+timedelta(seconds=15))
        scheduler.add_job(stock_news,"interval",minutes=3,args=["HK"],id="hk-stock-news-archive",
            max_instances=1,coalesce=True,misfire_grace_time=60,next_run_time=now+timedelta(seconds=90))
        scheduler.add_job(repair_notice_links,"interval",minutes=2,id="notice-relink",
            max_instances=1,coalesce=True,misfire_grace_time=60,next_run_time=now+timedelta(seconds=3))
        try:
            from app.platform.collector_health import monitor_scheduler
            monitor_scheduler(scheduler)
            scheduler.start()
        except (KeyboardInterrupt,SystemExit):
            scheduler.shutdown(wait=True)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
