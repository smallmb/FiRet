"""ORM/data definitions owned by this module; existing physical schema unchanged."""
from __future__ import annotations
from datetime import date, datetime
from decimal import Decimal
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
from sqlalchemy.orm import Mapped, mapped_column
from app.platform.database import Base
from app.platform.clock import _now_utc

class InstrumentDimension(Base):
    """为 A 股、港股和两地指数提供统一证券标识。"""

    __tablename__ = "dim_instrument"
    __table_args__ = (
        UniqueConstraint("instrument_type", "symbol", name="uq_dim_instrument_type_symbol"),
        Index("ix_dim_instrument_market_type", "market", "instrument_type"),
        {"comment": "统一证券维度表，为股票、指数、财务、新闻和分析结果提供跨市场标识。"},
    )

    instrument_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment="统一证券维度主键。")
    symbol: Mapped[str] = mapped_column(String(24), nullable=False, comment="带交易所前缀的系统证券代码。")
    instrument_type: Mapped[str] = mapped_column(String(12), nullable=False, comment="证券类型，取 stock 或 index。")
    security_kind: Mapped[str] = mapped_column(String(24), nullable=False, server_default="unknown", comment="细分品类：company/etf/leveraged/index/unknown；独立于市场。")
    market: Mapped[str] = mapped_column(String(8), nullable=False, comment="市场范围，取 CN 或 HK。")
    name: Mapped[str] = mapped_column(String(120), nullable=False, comment="证券或指数的来源名称。")
    currency: Mapped[str] = mapped_column(String(8), nullable=False, comment="报价币种或指数计价单位。")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, comment="证券是否仍在维护范围内。")
    is_delisted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false", comment="证券是否已退市。")
    delisted_at: Mapped[date | None] = mapped_column(Date, nullable=True, comment="交易所终止上市/退市日期。")
    source: Mapped[str] = mapped_column(String(80), nullable=False, comment="统一证券资料来源。")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc, comment="最近一次更新统一证券资料的时间。")
