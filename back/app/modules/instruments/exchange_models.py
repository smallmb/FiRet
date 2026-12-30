"""ORM/data definitions owned by this module; existing physical schema unchanged."""
from __future__ import annotations
from datetime import date, datetime
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.platform.database import Base
from app.platform.clock import _now_utc

class _StockDimensionColumns:
    """复用 A 股和港股证券维度中的共同字段。"""

    symbol: Mapped[str] = mapped_column(String(24), primary_key=True, comment="系统内证券唯一标识。")
    code: Mapped[str] = mapped_column(String(12), nullable=False, index=True, comment="证券代码。")
    market: Mapped[str] = mapped_column(String(8), nullable=False, index=True, comment="交易市场代码。")
    name: Mapped[str] = mapped_column(String(120), nullable=False, comment="证券名称。")
    exchange: Mapped[str] = mapped_column(String(32), nullable=False, comment="所属交易所名称。")
    currency: Mapped[str] = mapped_column(String(8), nullable=False, comment="报价币种代码。")
    sector: Mapped[str | None] = mapped_column(String(120), comment="所属板块。")
    industry: Mapped[str | None] = mapped_column(String(120), comment="所属行业。")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, comment="证券是否处于有效状态。")
    is_delisted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false", comment="证券是否已退市。")
    delisted_at: Mapped[date | None] = mapped_column(Date, nullable=True, comment="交易所终止上市/退市日期。")
    source: Mapped[str] = mapped_column(String(80), nullable=False, comment="维度资料来源。")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc, comment="最近一次采集时间。")

class AStockDimension(_StockDimensionColumns, Base):
    """保存沪深北 A 股证券的维度资料。"""

    __tablename__ = "dim_a_stock"
    __table_args__ = {"comment": "A 股证券维度表，存放代码、名称、交易所、币种和行业等相对稳定资料。"}

class HKStockDimension(_StockDimensionColumns, Base):
    """保存香港上市股票的维度资料。"""

    __tablename__ = "dim_hk_stock"
    __table_args__ = {"comment": "港股证券维度表，存放代码、名称、交易所、币种和行业等相对稳定资料。"}

class _IndexDimensionColumns:
    """复用大陆指数和香港指数维度中的共同字段。"""

    symbol: Mapped[str] = mapped_column(String(24), primary_key=True, comment="系统内指数唯一标识。")
    code: Mapped[str] = mapped_column(String(16), nullable=False, index=True, comment="指数代码。")
    market: Mapped[str] = mapped_column(String(8), nullable=False, index=True, comment="指数所属市场或编制机构代码。")
    name: Mapped[str] = mapped_column(String(120), nullable=False, comment="指数名称。")
    display_name: Mapped[str | None] = mapped_column(String(120), comment="本项目采用的展示名称。")
    category: Mapped[str | None] = mapped_column(String(32), index=True, comment="指数分类，例如宽基、行业或规模指数。")
    currency: Mapped[str] = mapped_column(String(8), nullable=False, comment="指数显示单位或币种代码。")
    source: Mapped[str] = mapped_column(String(80), nullable=False, comment="指数维度资料来源。")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc, comment="最近一次采集时间。")

class MainlandIndexDimension(_IndexDimensionColumns, Base):
    """保存中国大陆指数的维度资料。"""

    __tablename__ = "dim_mainland_index"
    __table_args__ = {"comment": "中国大陆指数维度表，覆盖上证、深证、中证及其他大陆指数。"}

class HKIndexDimension(_IndexDimensionColumns, Base):
    """保存中国香港指数的维度资料。"""

    __tablename__ = "dim_hk_index"
    __table_args__ = {"comment": "中国香港指数维度表，存放恒生及其他香港市场指数资料。"}
