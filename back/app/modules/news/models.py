"""ORM/data definitions owned by this module; existing physical schema unchanged."""
from __future__ import annotations
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.platform.database import Base
from app.platform.clock import _now_utc

class NewsSource(Base):
    """维护 RSSHub 和官方 RSS 新闻来源配置。"""

    __tablename__ = "dim_news_source"
    __table_args__ = (
        CheckConstraint("market_scope IN ('CN', 'HK', 'BOTH')", name="ck_news_source_market_scope"),
        UniqueConstraint("source_code", name="uq_news_source_code"),
        {"comment": "新闻来源维度表，登记来源类型、订阅地址、适用市场和启用状态。"},
    )

    source_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment="新闻来源记录主键。")
    source_code: Mapped[str] = mapped_column(String(64), nullable=False, comment="项目内稳定使用的新闻来源代码。")
    source_name: Mapped[str] = mapped_column(String(120), nullable=False, comment="新闻来源显示名称。")
    provider_type: Mapped[str] = mapped_column(String(24), nullable=False, comment="接入类型，例如 RSSHub 或 official_rss。")
    market_scope: Mapped[str] = mapped_column(String(8), nullable=False, default="BOTH", comment="来源适用市场，取 CN、HK 或 BOTH。")
    feed_url: Mapped[str] = mapped_column(Text, nullable=False, comment="完整 RSS、Atom 或 RSSHub 订阅地址。")
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, comment="是否启用该来源的新闻同步。")
    refresh_minutes: Mapped[int] = mapped_column(nullable=False, default=3, comment="建议的新闻同步间隔，单位为分钟。")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), comment="新闻来源配置创建时间。")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now(), comment="新闻来源配置最近修改时间。")

class NewsArticle(Base):
    """保存新闻标题、摘要、来源链接和采集时间等元数据。"""

    __tablename__ = "fact_news_article"
    __table_args__ = (
        UniqueConstraint("source_id", "dedupe_key", name="uq_news_article_source_dedupe"),
        Index("ix_news_article_published_at", "published_at"),
        Index("ix_news_article_source_published", "source_id", "published_at"),
        Index("ix_news_article_global_dedupe_key", "dedupe_key"),
        {"comment": "新闻文章事实表，仅保存新闻元数据和摘要，不代替新闻源发布全文。"},
    )

    article_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment="新闻文章记录主键。")
    source_id: Mapped[int] = mapped_column(ForeignKey("dim_news_source.source_id", ondelete="RESTRICT"), nullable=False, comment="关联新闻来源。")
    dedupe_key: Mapped[str] = mapped_column(String(64), nullable=False, comment="来源范围内基于原文标识或链接生成的去重键。")
    external_id: Mapped[str | None] = mapped_column(String(160), comment="新闻源提供的原始文章标识。")
    title: Mapped[str] = mapped_column(String(500), nullable=False, comment="新闻标题。")
    summary: Mapped[str | None] = mapped_column(Text, comment="新闻源提供的摘要或简短导语。")
    canonical_url: Mapped[str] = mapped_column(Text, nullable=False, comment="原新闻页面的规范链接。")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), comment="新闻源披露的发布时间。")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc, comment="本系统抓取该新闻的时间。")
    language: Mapped[str | None] = mapped_column(String(16), comment="文章语言代码，例如 zh-CN 或 en。")
    content_hash: Mapped[str | None] = mapped_column(String(64), comment="标题与摘要规范化后生成的内容校验值。")
    story_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True, comment="跨源规范化标题指纹（SHA-256），用于跨媒体去重。")
    duplicate_sources: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True, comment="被合并的同题其他来源记录（source/url/published_at）。")

class NewsInstrumentRelation(Base):
    """维护新闻文章与 A 股、港股标的之间的多对多关联。"""

    __tablename__ = "rel_news_stock"
    __table_args__ = (
        CheckConstraint("relevance_score >= 0 AND relevance_score <= 1", name="ck_news_stock_relevance_range"),
        Index("ix_news_stock_instrument", "instrument_id", "article_id"),
        {"comment": "新闻证券关联表，一篇新闻可关联多只股票，并保存关联方法和相关度。"},
    )

    article_id: Mapped[int] = mapped_column(ForeignKey("fact_news_article.article_id", ondelete="CASCADE"), primary_key=True, comment="关联新闻文章。")
    instrument_id: Mapped[int] = mapped_column(ForeignKey("dim_instrument.instrument_id", ondelete="RESTRICT"), primary_key=True, comment="关联统一证券维度中的股票标的。")
    relevance_score: Mapped[Decimal | None] = mapped_column(Numeric(6, 5), comment="新闻与该标的的相关度，范围为 0 到 1。")
    relation_method: Mapped[str] = mapped_column(String(24), nullable=False, comment="关联依据，例如股票代码、名称规则或模型识别。")
    evidence: Mapped[str | None] = mapped_column(Text, comment="用于解释该新闻关联标的的匹配依据。")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), comment="新闻与标的关联创建时间。")
