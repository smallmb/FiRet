"""Fetch verified self-hosted RSSHub feeds and persist source, articles and stock links."""
from __future__ import annotations
import argparse
import hashlib
import html
import json
import logging
import os
from time import monotonic
from threading import Lock
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
import xml.etree.ElementTree as ET
import httpx
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[3] / ".env")
from app.platform.database import get_session_factory
from app.platform.collector_lock import collector_lock
from app.platform.sync_log import log_sync

LOGGER = logging.getLogger(__name__)
from app.modules.news.models import NewsSource, NewsArticle, NewsInstrumentRelation
from app.modules.news.dedupe import (
    ensure_news_dedupe_columns,
    find_canonical_duplicate,
    merge_duplicate_source,
    story_fingerprint,
)
from app.modules.instruments.exchange_models import AStockDimension, HKStockDimension
from app.modules.instruments.instrument_model import InstrumentDimension

from app.modules.news.sources import FEEDS, DIRECT_FEEDS
from app.adapters.rsshub.client import local_feed_url,fetch_feed
from app.modules.news.normalization import BAD_QUERY_KEYS,TextExtractor,clear_markup,normalize_url,parse_time,parse_feed,normalize_direct
# 同花顺快讯采用单独的增量轮询；其余全局新闻源统一按三分钟调度。
FUYAO_FLASH_TAG_ID=21103
FUYAO_FLASH_INTERVAL_SECONDS=30
_fuyao_flash_cursor=None
_fuyao_flash_lock=Lock()
_fuyao_flash_failures=0
_fuyao_flash_backoff_until=0
# Known legacy route still returns 2024 records; manual probes remain available.
DEFAULT_DISABLED={"cls_hk"}
def refresh_minutes(code):
    return 1 if code=="fuyao_flash" else 3







def aliases(session):
    found={}
    for model in (AStockDimension,HKStockDimension):
        for symbol,name in session.execute(
            select(model.symbol,model.name).where(model.is_active.is_(True),model.is_delisted.is_(False))
        ).all():
            name=(name or "").strip()
            if len(name)<4 and name not in ("比亚迪","中国移动"):continue
            if not name or name.isdigit() or name.startswith(("ST","*ST")):continue
            found.setdefault(name,set()).add(symbol)
    available={symbol:iid for symbol,iid in session.execute(select(
        InstrumentDimension.symbol,InstrumentDimension.instrument_id).where(
        InstrumentDimension.instrument_type=="stock",
        InstrumentDimension.is_active.is_(True),
        InstrumentDimension.is_delisted.is_(False),
    )).all()}
    return [(name,sorted(available[s] for s in symbols if s in available))
        for name,symbols in sorted(found.items(),key=lambda i:len(i[0]),reverse=True)]

def link_stocks(session,article_id,title,summary,matches):
    # Three-character names require title mention to limit ambiguous association.
    combined=(title or "")+" "+(summary or "")
    inserted=0
    selected=set()
    for name,iids in matches:
        if (name not in title if len(name)<4 else name not in combined):
            continue
        for iid in iids:
            if iid in selected:
                continue
            if len(selected) >= 12:
                return inserted
            selected.add(iid)
            stmt=pg_insert(NewsInstrumentRelation).values(
                article_id=article_id,instrument_id=iid,relevance_score="0.85" if name in title else "0.65",
                relation_method="name_exact_match",evidence=f"出现公司名称：{name}"[:200],
            ).on_conflict_do_nothing(index_elements=["article_id","instrument_id"])
            inserted+=1 if session.execute(stmt.returning(NewsInstrumentRelation.article_id)).scalar_one_or_none() is not None else 0
        if len(selected)>=12:break
    return inserted







def sync_one(code,feed_info,base_url,max_items=100):
    name,path,scope=feed_info
    url = local_feed_url(base_url, path)
    articles = parse_feed(fetch_feed(url), max_items=max_items)
    return persist_articles(code, name, scope, url, "RSSHub", articles)


def sync_direct(code, max_items=100):
    from app.adapters.akshare.business import fetch
    name, api, scope, url = DIRECT_FEEDS[code]
    articles = normalize_direct(fetch(api, {}, timeout=30), max_items)
    return persist_articles(code, name, scope, url, "AKShare", articles)


def _latest_fuyao_flash_cursor(items):
    """从快讯列表中选择时间最新且可回传的增量游标。"""
    latest=None
    for item in items:
        if not isinstance(item,dict):continue
        seq=item.get("seq");created=item.get("create_time_ms")
        if not isinstance(seq,str) or not seq or len(seq)>160:continue
        if type(created) is not int or created%1000:continue
        candidate={"seq":seq,"create_time_ms":created}
        if latest is None or created>latest["create_time_ms"]:latest=candidate
    return latest


def _load_fuyao_flash_cursor():
    """从已入库快讯恢复游标，避免采集进程重启后重新读取首屏。"""
    with get_session_factory()() as session:
        row=session.execute(select(NewsArticle.external_id,NewsArticle.published_at)
            .join(NewsSource,NewsSource.source_id==NewsArticle.source_id)
            .where(NewsSource.source_code=="fuyao_flash",NewsArticle.external_id.isnot(None),
                   NewsArticle.published_at.isnot(None))
            .order_by(NewsArticle.published_at.desc(),NewsArticle.article_id.asc()).limit(1)).first()
    if not row or not isinstance(row[0],str) or not row[0]:return None
    published=row[1]
    if published.tzinfo is None:published=published.replace(tzinfo=timezone.utc)
    created=round(published.timestamp()*1000)
    return {"seq":row[0],"create_time_ms":created} if created%1000==0 else None


def sync_fuyao_flash():
    """用同花顺游标接口增量采集全局快讯，并保留新闻源提供的创建时间。"""
    global _fuyao_flash_cursor,_fuyao_flash_failures,_fuyao_flash_backoff_until
    from app.adapters.fuyao.client import get as fuyao_get,ProviderError
    from app.adapters.fuyao.credentials import read_key
    from app.adapters.fuyao.normalize import news as normalize_fuyao_news

    now_tick=monotonic()
    if now_tick<_fuyao_flash_backoff_until:return {"deferred":"API 限流或故障退避"}
    started=datetime.now(timezone.utc)
    try:
        key=read_key()
        if not key:return {"skipped":"未配置同花顺 API Key"}
        with _fuyao_flash_lock:
            if _fuyao_flash_cursor is None:_fuyao_flash_cursor=_load_fuyao_flash_cursor()
            if _fuyao_flash_cursor is None:
                data=fuyao_get(key,"flash",{"tag_id":FUYAO_FLASH_TAG_ID,"seq":"0"})
                mode="list"
            else:
                data=fuyao_get(key,"flash_refresh",{"tag_id":FUYAO_FLASH_TAG_ID,**_fuyao_flash_cursor})
                mode="refresh"
            raw_items=data.get("items")
            if not isinstance(raw_items,list):raise ValueError("同花顺快讯响应缺少 items 列表")
            articles,links=normalize_fuyao_news(data,flash=True)
            if raw_items and not articles:raise ValueError("同花顺快讯没有可入库的来源链接或时间")
            result=(persist_articles("fuyao_flash","同花顺快讯","CN",
                                     "https://news.10jqka.com.cn/realtimenews.html","Fuyao",articles,
                                     verified_links=links)
                    if articles else {"articles":0,"articles_seen":0,"stock_links_added":0,
                                      "latest_published_at":None,"latest_age_minutes":None})
            cursor=_latest_fuyao_flash_cursor(raw_items)
            if cursor:_fuyao_flash_cursor=cursor
        _fuyao_flash_failures=0;_fuyao_flash_backoff_until=0
        try:
            log_sync("news:fuyao_flash","success",started,datetime.now(timezone.utc),result["articles"],
                     f"mode={mode}; seen={result['articles_seen']}; latest={result['latest_published_at']}; "
                     f"age_min={result['latest_age_minutes']}")
        except Exception:LOGGER.warning("无法保存同花顺快讯采集记录")
        print(json.dumps({"fuyao_flash":{**result,"mode":mode}},ensure_ascii=False),flush=True)
        return result
    except Exception as error:
        _fuyao_flash_failures+=1
        throttled=(isinstance(error,ProviderError) and error.code in (2004,4001,429))
        retry=300 if throttled else min(300,30*2**min(_fuyao_flash_failures-1,4))
        _fuyao_flash_backoff_until=monotonic()+retry
        message=(f"code={error.code}" if isinstance(error,ProviderError) else type(error).__name__)
        try:log_sync("news:fuyao_flash","failed",started,datetime.now(timezone.utc),0,message)
        except Exception:LOGGER.warning("无法保存同花顺快讯错误记录")
        LOGGER.warning("同花顺快讯采集失败，%s 秒后重试：%s",retry,message)
        return {"error":message,"retry_in_seconds":retry}


def persist_articles(code, name, scope, url, provider, articles, *, verified_links=None):
    verified_links = verified_links or {}
    if not articles:
        raise ValueError("source has no valid articles")
    ensure_news_dedupe_columns()
    with get_session_factory()() as session,session.begin():
        # Fetch and parse outside the transaction. Serialize canonical article
        # lookup/insert across feeds, even when scheduled on separate threads.
        session.execute(text("SET LOCAL lock_timeout = '15s'"))
        session.execute(text("SELECT pg_advisory_xact_lock(734120261112)"))
        source_row={
            "source_code":code,"source_name":name,"provider_type":provider,
            "market_scope":scope,"feed_url":url,"is_enabled":True,"refresh_minutes":refresh_minutes(code),
        }
        stmt=pg_insert(NewsSource).values(source_row).on_conflict_do_update(
            index_elements=["source_code"],set_={k:v for k,v in source_row.items() if k!="source_code"}
        ).returning(NewsSource.source_id)
        source_id=session.execute(stmt).scalar_one()
        requested={symbol for links in verified_links.values() for symbol,_,_ in links}
        instruments=dict(session.execute(select(InstrumentDimension.symbol,InstrumentDimension.instrument_id).where(
            InstrumentDimension.symbol.in_(requested),InstrumentDimension.instrument_type=="stock")).all()) if requested else {}
        def attach_verified(article_id,key):
            count=0
            for symbol,method,evidence in verified_links.get(key,()):
                iid=instruments.get(symbol)
                if iid is None:continue
                stmt=pg_insert(NewsInstrumentRelation).values(article_id=article_id,instrument_id=iid,
                    relevance_score="1.0" if method=="notice_code" else "0.95",relation_method=method,evidence=evidence[:200])
                stmt=stmt.on_conflict_do_update(index_elements=["article_id","instrument_id"],set_={
                    "relevance_score":stmt.excluded.relevance_score,"relation_method":stmt.excluded.relation_method,
                    "evidence":stmt.excluded.evidence},where=NewsInstrumentRelation.relevance_score<stmt.excluded.relevance_score)
                count+=int(session.execute(stmt.returning(NewsInstrumentRelation.article_id)).scalar_one_or_none() is not None)
            return count
        matches=None
        news_count=0
        deduped_count=0
        link_count=0
        existing_keys={key:(aid,digest) for key,aid,digest in session.execute(select(NewsArticle.dedupe_key,NewsArticle.article_id,NewsArticle.content_hash).where(NewsArticle.dedupe_key.in_([a["dedupe_key"] for a in articles]))).all()}
        batch_fingerprints={}
        for article in articles:
            # A story may occur in the global and market-specific route of the same publisher.
            # Keep one canonical article across routes, while preserving its stock associations.
            existing=existing_keys.get(article["dedupe_key"])
            if existing is not None:
                article_id, old_hash=existing
                link_count+=attach_verified(article_id,article["dedupe_key"])
                if old_hash!=article["content_hash"]:
                    if matches is None:matches=aliases(session)
                    link_count+=link_stocks(session,article_id,article["title"],article.get("summary"),matches)
                continue
            fp=story_fingerprint(article.get("title"))
            article["story_fingerprint"]=fp
            # 跨源去重：在 24 小时滑动窗口内命中同题主稿时，合并来源与关联股票，不再冗余写新行。
            dup_match=(batch_fingerprints.get(fp) if fp else None) or find_canonical_duplicate(
                session, article.get("title"), article.get("published_at"), fingerprint=fp
            )
            if dup_match is not None:
                canonical_id, canonical_summary=dup_match
                deduped_count+=1
                merge_duplicate_source(
                    session,
                    canonical_id,
                    source_name=name,
                    canonical_url=article["canonical_url"],
                    published_at=article.get("published_at"),
                    summary=article.get("summary"),
                    existing_summary=canonical_summary,
                )
                link_count+=attach_verified(canonical_id,article["dedupe_key"])
                if matches is None:matches=aliases(session)
                link_count+=link_stocks(session,canonical_id,article["title"],article.get("summary"),matches)
                continue
            article.update({"source_id":source_id,"fetched_at":datetime.now(timezone.utc)})
            stmt0=pg_insert(NewsArticle).values(article)
            stmt=stmt0.on_conflict_do_update(
                index_elements=["source_id","dedupe_key"],
                set_={k:getattr(stmt0.excluded,k) for k in (
                    "title","summary","published_at","fetched_at","content_hash","story_fingerprint"
                )},
            ).returning(NewsArticle.article_id)
            article_id=session.execute(stmt).scalar_one()
            news_count+=1
            link_count+=attach_verified(article_id,article["dedupe_key"])
            existing_keys[article["dedupe_key"]]=(article_id,article["content_hash"])
            if fp:
                batch_fingerprints[fp]=(article_id,article.get("summary"))
            if matches is None:matches=aliases(session)
            link_count+=link_stocks(session,article_id,article["title"],article.get("summary"),matches)
    latest=max((a["published_at"] for a in articles if a.get("published_at")),default=None)
    return {"articles":news_count,"articles_seen":len(articles),"deduped":deduped_count,"stock_links_added":link_count,
            "latest_published_at":latest.isoformat() if latest else None,
            "latest_age_minutes":round((datetime.now(timezone.utc)-latest).total_seconds()/60,2) if latest else None}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--sources",default=",".join(code for code in [*FEEDS,*DIRECT_FEEDS] if code not in DEFAULT_DISABLED))
    parser.add_argument("--max-items",type=int,default=100)
    parser.add_argument("--base-url",default=os.getenv("RSSHUB_BASE_URL", "http://127.0.0.1:1200"))
    parser.add_argument("--schedule",action="store_true",help="全局新闻源每 3 分钟调度，并轮询同花顺快讯增量接口")
    args=parser.parse_args()
    codes = list(dict.fromkeys(v.strip() for v in args.sources.split(",") if v.strip()))
    if not codes or any(code not in FEEDS and code not in DIRECT_FEEDS for code in codes):
        parser.error("Select at least one configured news source")

    failure_lock=Lock()
    failures={}
    def sync_source(code):
        with failure_lock:
            strikes,until=failures.get(code,(0,0))
            if monotonic()<until:return {"deferred":"source backoff"}
        started = datetime.now(timezone.utc)
        try:
            result = (sync_direct(code, max_items=max(1,min(args.max_items,300))) if code in DIRECT_FEEDS else
                      sync_one(code, FEEDS[code], args.base_url, max_items=max(1,min(args.max_items,300))))
        except Exception as error:
            result = {"error":type(error).__name__+":"+str(error)[:200]}
        with failure_lock:
            if "error" in result:
                strikes+=1
                failures[code]=(strikes,monotonic()+min(60 * refresh_minutes(code) - 45, 30 * 2**min(strikes,4)))
            else:failures.pop(code,None)
        try:
            log_sync(f"news:{code}", "failed" if "error" in result else "success",
                     started, datetime.now(timezone.utc), result.get("articles", 0),
                     result.get("error") or f"seen={result.get('articles_seen', 0)}; latest={result.get('latest_published_at')}; age_min={result.get('latest_age_minutes')}")
        except Exception:
            LOGGER.warning("Could not persist news collector metrics: %s", code)
        print(json.dumps({code:result}, ensure_ascii=False), flush=True)
        return result

    with collector_lock(734120261106) as acquired:
        if not acquired:
            print("News collector already running", flush=True)
            return 1
        if args.schedule:
            from apscheduler.executors.pool import ThreadPoolExecutor
            from apscheduler.schedulers.blocking import BlockingScheduler
            from datetime import timedelta
            scheduler = BlockingScheduler(timezone="Asia/Shanghai",
                                          executors={"default":ThreadPoolExecutor(3)})
            # 全局来源各自按三分钟运行，同花顺快讯使用单独的三十秒游标轮询。
            for offset, code in enumerate(codes):
                scheduler.add_job(sync_source, trigger="interval", minutes=refresh_minutes(code), args=[code],
                                  id=f"news:{code}", max_instances=1, coalesce=True,
                                  misfire_grace_time=45,
                                  next_run_time=datetime.now(timezone.utc)+timedelta(seconds=offset*10))
            scheduler.add_job(sync_fuyao_flash,trigger="interval",seconds=FUYAO_FLASH_INTERVAL_SECONDS,
                              id="news:fuyao_flash",max_instances=1,coalesce=True,misfire_grace_time=20,
                              next_run_time=datetime.now(timezone.utc)+timedelta(seconds=3))
            try:
                from app.platform.collector_health import monitor_scheduler
                monitor_scheduler(scheduler)
                scheduler.start()
            except (KeyboardInterrupt, SystemExit):
                scheduler.shutdown(wait=True)
        else:
            results=[sync_source(code) for code in codes]
            results.append(sync_fuyao_flash())
            return int(any("error" in result for result in results))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
