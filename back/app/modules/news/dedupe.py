"""跨源新闻去重：入库前置指纹/相似度查重与存量历史重复新闻归并清理。"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import logging
from pathlib import Path
import re
from typing import Any
import unicodedata

from sqlalchemy import delete, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.modules.news.models import NewsArticle, NewsInstrumentRelation, NewsSource
from app.platform.database import get_engine, get_session_factory

LOGGER = logging.getLogger(__name__)

DEFAULT_WINDOW_HOURS = 24
_COLUMNS_READY = False

_SOURCE_PREFIX_RE = re.compile(
    r"^(?:财联社|格隆汇|华尔街见闻|同花顺|东方财富|富途(?:资讯)?|证券时报|新浪财经|界面新闻|每经AI快讯|智通财经|中证报|上海证券报)"
    r"\s*(?:\d{1,2}月\d{1,2}(?:日电|日)?[｜|:：，,\s]*)?",
)
_RATE_CLAUSE_RE = re.compile(r"操作利率为\d+(?:\.\d+)?%?")
_DATE_TOKEN_RE = re.compile(r"\d{1,2}月\d{1,2}日")
_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
_NON_WORD_RE = re.compile(r"[^\w.%]+", re.UNICODE)

_DDL_STATEMENTS = (
    "ALTER TABLE fact_news_article ADD COLUMN IF NOT EXISTS story_fingerprint VARCHAR(64)",
    "ALTER TABLE fact_news_article ADD COLUMN IF NOT EXISTS duplicate_sources JSONB",
    "CREATE INDEX IF NOT EXISTS ix_news_article_story_fp_pub ON fact_news_article (story_fingerprint, published_at DESC)",
)


def ensure_news_dedupe_columns() -> None:
    """幂等补充跨源去重字段与复合索引，不影响既有表数据。"""
    global _COLUMNS_READY
    if _COLUMNS_READY:
        return
    with get_engine().begin() as connection:
        for ddl in _DDL_STATEMENTS:
            connection.execute(text(ddl))
    _COLUMNS_READY = True


def normalize_story_title(title: str | None) -> str:
    """去掉媒体电头、统一常见简称与方向词，降低不同来源改写标题的差异。"""
    raw = unicodedata.normalize("NFKC", (title or "").strip()).lower()
    if not raw:
        return ""
    cleaned = _SOURCE_PREFIX_RE.sub("", raw)
    cleaned = (
        cleaned.replace("中国央行", "央行")
        .replace("人民币", "")
        .replace("中国", "")
        .replace("日本", "日")
        .replace("国债", "债")
        .replace("香港恒生指数", "恒指")
        .replace("恒生指数", "恒指")
        .replace("恒生科技指数", "科指")
        .replace("个基点", "bp")
        .replace("基点", "bp")
        .replace("上涨", "涨")
        .replace("上升", "涨")
        .replace("走高", "涨")
        .replace("下跌", "跌")
        .replace("下降", "跌")
        .replace("走低", "跌")
        .replace("进行", "")
        .replace("开展", "")
        .replace("今日", "")
        .replace("今天", "")
    )
    cleaned = _RATE_CLAUSE_RE.sub("", cleaned)
    return _NON_WORD_RE.sub("", cleaned)


def story_fingerprint(title: str | None) -> str | None:
    """对足够长且具备区分度的规范化标题生成 SHA-256 指纹。"""
    normalized = normalize_story_title(title)
    if len(normalized) < 6:
        return None
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _bigrams(text_value: str) -> set[str]:
    return {text_value[i : i + 2] for i in range(len(text_value) - 1)} if len(text_value) >= 2 else set()


def _numeric_anchors(normalized: str) -> set[str]:
    without_dates = _DATE_TOKEN_RE.sub("", normalized)
    return set(_NUMBER_RE.findall(without_dates))


def is_same_story(
    left_title: str | None,
    left_pub: datetime | None,
    right_title: str | None,
    right_pub: datetime | None,
    *,
    window_hours: int = DEFAULT_WINDOW_HOURS,
) -> bool:
    """判断两篇新闻在滑动时间窗内是否属于同一事件的跨源重复报道。"""
    left_norm = normalize_story_title(left_title)
    right_norm = normalize_story_title(right_title)
    if len(left_norm) < 6 or len(right_norm) < 6:
        return False

    if left_pub is not None and right_pub is not None:
        if abs((left_pub - right_pub).total_seconds()) > window_hours * 3600:
            return False
    elif left_norm != right_norm:
        return False

    if left_norm == right_norm:
        return True

    left_grams = _bigrams(left_norm)
    right_grams = _bigrams(right_norm)
    shorter = min(len(left_grams), len(right_grams))
    if shorter == 0:
        return False

    common = len(left_grams & right_grams)
    containment = common / shorter
    dice = (2 * common) / (len(left_grams) + len(right_grams))

    left_nums = _numeric_anchors(left_norm)
    right_nums = _numeric_anchors(right_norm)
    if left_nums and right_nums:
        # 较短数字集合必须完全包含于另一方，避免“3000亿元7天期”和“5000亿元7天期”因共享“7”被误合并。
        no_conflict = left_nums <= right_nums or right_nums <= left_nums
        return no_conflict and containment >= 0.68 and dice >= 0.52
    return containment >= 0.85 and dice >= 0.74


def find_canonical_duplicate(
    session: Any,
    title: str | None,
    published_at: datetime | None,
    *,
    window_hours: int = DEFAULT_WINDOW_HOURS,
    fingerprint: str | None = None,
) -> tuple[int, str | None] | None:
    """在最近时间窗内查重：先走指纹索引精确匹配，再对近期快讯做模糊相似度匹配。"""
    fp = fingerprint if fingerprint is not None else story_fingerprint(title)
    if not fp:
        return None

    delta = timedelta(hours=window_hours)
    exact_stmt = select(NewsArticle.article_id, NewsArticle.summary).where(NewsArticle.story_fingerprint == fp)
    if published_at is not None:
        exact_stmt = exact_stmt.where(
            NewsArticle.published_at.is_not(None),
            NewsArticle.published_at >= published_at - delta,
            NewsArticle.published_at <= published_at + delta,
        )
    exact_row = session.execute(
        exact_stmt.order_by(NewsArticle.published_at.asc().nullslast(), NewsArticle.article_id.asc()).limit(1)
    ).first()
    if exact_row is not None:
        return int(exact_row[0]), exact_row[1]

    if published_at is None:
        return None

    # 仅在滑动窗口内检查最近 250 条新闻，兼顾跨源标题改写识别与入库性能。
    recent_rows = session.execute(
        select(NewsArticle.article_id, NewsArticle.title, NewsArticle.published_at, NewsArticle.summary)
        .where(
            NewsArticle.published_at.is_not(None),
            NewsArticle.published_at >= published_at - delta,
            NewsArticle.published_at <= published_at + delta,
        )
        .order_by(NewsArticle.published_at.desc(), NewsArticle.article_id.asc())
        .limit(250)
    ).all()
    for article_id, existing_title, existing_pub, existing_summary in recent_rows:
        if is_same_story(existing_title, existing_pub, title, published_at, window_hours=window_hours):
            return int(article_id), existing_summary
    return None


def merge_duplicate_source(
    session: Any,
    canonical_id: int,
    *,
    source_name: str,
    canonical_url: str,
    published_at: datetime | None,
    summary: str | None = None,
    existing_summary: str | None = None,
) -> None:
    """将重复报道的媒体来源与时间记录到主稿 duplicate_sources，不覆盖首发时间戳。"""
    current = session.execute(
        select(NewsArticle.duplicate_sources).where(NewsArticle.article_id == canonical_id)
    ).scalar_one_or_none()
    entries = list(current) if isinstance(current, list) else []
    if not any(isinstance(item, dict) and item.get("url") == canonical_url for item in entries):
        entries.append(
            {
                "source": source_name,
                "url": canonical_url,
                "published_at": published_at.isoformat() if published_at else None,
            }
        )
    values: dict[str, Any] = {"duplicate_sources": entries[-20:]}
    if not (existing_summary or "").strip() and (summary or "").strip():
        values["summary"] = summary
    session.execute(
        update(NewsArticle).where(NewsArticle.article_id == canonical_id).values(**values)
    )


def backfill_fingerprints(batch_size: int = 20000) -> int:
    """为存量未计算 story_fingerprint 的新闻分批补齐指纹。"""
    ensure_news_dedupe_columns()
    updated_total = 0
    last_id = 0
    while True:
        with get_session_factory()() as session:
            rows = session.execute(
                select(NewsArticle.article_id, NewsArticle.title)
                .where(NewsArticle.article_id > last_id, NewsArticle.story_fingerprint.is_(None))
                .order_by(NewsArticle.article_id.asc())
                .limit(batch_size)
            ).all()
        if not rows:
            break
        last_id = int(rows[-1][0])
        payload = []
        for aid, title in rows:
            fp = story_fingerprint(title)
            if fp:
                payload.append({"aid": int(aid), "fp": fp})
        if payload:
            with get_engine().begin() as conn:
                conn.execute(
                    text("UPDATE fact_news_article SET story_fingerprint = :fp WHERE article_id = :aid"),
                    payload,
                )
            updated_total += len(payload)
    return updated_total


def cleanup_historical_duplicates(
    *,
    dry_run: bool = True,
    window_hours: int = DEFAULT_WINDOW_HOURS,
) -> dict[str, int]:
    """按 story_fingerprint + 时间窗归并历史跨源重复新闻，保留最早首发并迁移股票关联。"""
    ensure_news_dedupe_columns()
    backfilled = backfill_fingerprints()
    window_seconds = window_hours * 3600

    with get_session_factory()() as session:
        dup_fps = session.scalars(
            select(NewsArticle.story_fingerprint)
            .where(NewsArticle.story_fingerprint.is_not(None))
            .group_by(NewsArticle.story_fingerprint)
            .having(text("count(*) > 1"))
        ).all()

    duplicate_groups = 0
    redundant_rows = 0
    migrated_links = 0
    deleted_rows = 0

    for offset in range(0, len(dup_fps), 500):
        chunk_fps = dup_fps[offset : offset + 500]
        with get_session_factory()() as session, session.begin():
            rows = session.execute(
                select(
                    NewsArticle.article_id,
                    NewsArticle.story_fingerprint,
                    NewsArticle.published_at,
                    NewsArticle.canonical_url,
                    NewsArticle.summary,
                    NewsSource.source_name,
                )
                .join(NewsSource, NewsSource.source_id == NewsArticle.source_id)
                .where(NewsArticle.story_fingerprint.in_(chunk_fps))
                .order_by(
                    NewsArticle.story_fingerprint.asc(),
                    NewsArticle.published_at.asc().nullslast(),
                    NewsArticle.article_id.asc(),
                )
            ).all()

            by_fp: dict[str, list[Any]] = {}
            for row in rows:
                by_fp.setdefault(row[1], []).append(row)

            ids_to_delete: list[int] = []
            for group_rows in by_fp.values():
                # 同一指纹内按时间窗切簇，避免把隔月或隔年的同名常态新闻（如月度产销快报）误合并。
                clusters: list[list[Any]] = []
                for row in group_rows:
                    pub = row[2]
                    if not clusters:
                        clusters.append([row])
                        continue
                    anchor_pub = clusters[-1][0][2]
                    if pub is not None and anchor_pub is not None:
                        if abs((pub - anchor_pub).total_seconds()) <= window_seconds:
                            clusters[-1].append(row)
                        else:
                            clusters.append([row])
                    elif pub is None and anchor_pub is None:
                        clusters[-1].append(row)
                    else:
                        clusters.append([row])

                for cluster in clusters:
                    if len(cluster) < 2:
                        continue
                    duplicate_groups += 1
                    canonical = cluster[0]
                    canonical_id = int(canonical[0])
                    canonical_summary = canonical[4]
                    dups = cluster[1:]
                    redundant_rows += len(dups)

                    if dry_run:
                        continue

                    dup_ids = [int(item[0]) for item in dups]
                    # 迁移关联股票到首发主记录。
                    rel_rows = session.execute(
                        select(
                            NewsInstrumentRelation.instrument_id,
                            NewsInstrumentRelation.relevance_score,
                            NewsInstrumentRelation.relation_method,
                            NewsInstrumentRelation.evidence,
                        ).where(NewsInstrumentRelation.article_id.in_(dup_ids))
                    ).all()
                    for iid, score, method, evidence in rel_rows:
                        ins = pg_insert(NewsInstrumentRelation).values(
                            article_id=canonical_id,
                            instrument_id=iid,
                            relevance_score=score,
                            relation_method=method,
                            evidence=evidence,
                        ).on_conflict_do_nothing(index_elements=["article_id", "instrument_id"])
                        migrated_links += int(
                            session.execute(ins.returning(NewsInstrumentRelation.article_id)).scalar_one_or_none()
                            is not None
                        )

                    for dup in dups:
                        merge_duplicate_source(
                            session,
                            canonical_id,
                            source_name=dup[5],
                            canonical_url=dup[3],
                            published_at=dup[2],
                            summary=dup[4],
                            existing_summary=canonical_summary,
                        )
                        if not (canonical_summary or "").strip() and (dup[4] or "").strip():
                            canonical_summary = dup[4]

                    ids_to_delete.extend(dup_ids)

            if not dry_run and ids_to_delete:
                res = session.execute(
                    delete(NewsArticle).where(NewsArticle.article_id.in_(ids_to_delete))
                )
                deleted_rows += int(res.rowcount or 0)

    return {
        "backfilled_fingerprints": backfilled,
        "duplicate_groups": duplicate_groups,
        "redundant_rows": redundant_rows,
        "migrated_links": migrated_links,
        "deleted_rows": deleted_rows,
        "dry_run": int(dry_run),
    }


if __name__ == "__main__":
    from dotenv import load_dotenv

    parser = argparse.ArgumentParser(description="跨源新闻去重与存量历史重复归并工具")
    parser.add_argument("--apply", action="store_true", help="执行实际归并清理（默认仅统计 dry-run）")
    parser.add_argument("--window-hours", type=int, default=DEFAULT_WINDOW_HOURS, help="跨源判重时间窗（小时）")
    args = parser.parse_args()

    load_dotenv(Path(__file__).resolve().parents[3] / ".env")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print(cleanup_historical_duplicates(dry_run=not args.apply, window_hours=args.window_hours))
