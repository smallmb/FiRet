"""ORM/data definitions owned by this module; existing physical schema unchanged."""
from __future__ import annotations
from datetime import date, datetime, timezone
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.platform.database import Base
from app.platform.clock import _now_utc

class StockQuote(Base):
    """保存最近一次成功采集的股票现货报价。"""

    __tablename__ = "stock_quote"

    symbol: Mapped[str] = mapped_column(ForeignKey("security.symbol", ondelete="CASCADE"), primary_key=True)
    as_of: Mapped[str | None] = mapped_column(String(40))
    price: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False)
    change: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, default=0)
    change_percent: Mapped[float] = mapped_column(Numeric(16, 8), nullable=False, default=0)
    open: Mapped[float | None] = mapped_column(Numeric(24, 8))
    high: Mapped[float | None] = mapped_column(Numeric(24, 8))
    low: Mapped[float | None] = mapped_column(Numeric(24, 8))
    previous_close: Mapped[float | None] = mapped_column(Numeric(24, 8))
    volume: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0)
    volume_unit: Mapped[str] = mapped_column(String(12), nullable=False, default="share")
    turnover: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0)
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    source_api: Mapped[str] = mapped_column(String(80), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc, index=True)

class StockDailyBar(Base):
    """按证券、交易日和复权方式保存标准化日 K。"""

    __tablename__ = "stock_daily_bar"
    __table_args__ = (
        UniqueConstraint("symbol", "trade_date", "adjust_mode", name="uq_stock_daily_bar_symbol_date_adjust"),
        Index("ix_stock_daily_bar_symbol_date", "symbol", "trade_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(ForeignKey("security.symbol", ondelete="CASCADE"), nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    adjust_mode: Mapped[str] = mapped_column(String(8), nullable=False, default="none")
    open: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False)
    high: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False)
    low: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False)
    close: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False)
    volume: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0)
    turnover: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    volume_unit: Mapped[str] = mapped_column(String(12), nullable=False, default="share")
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    source_api: Mapped[str] = mapped_column(String(80), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc)

class MarketIndexQuote(Base):
    """保存最近一次成功采集的指数报价。"""

    __tablename__ = "market_index_quote"

    symbol: Mapped[str] = mapped_column(ForeignKey("market_index.symbol", ondelete="CASCADE"), primary_key=True)
    as_of: Mapped[str | None] = mapped_column(String(40))
    price: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False)
    change: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, default=0)
    change_percent: Mapped[float] = mapped_column(Numeric(16, 8), nullable=False, default=0)
    volume: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0)
    turnover: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0)
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    source_api: Mapped[str] = mapped_column(String(80), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc, index=True)

class MarketIndexDailyBar(Base):
    """保存大陆与香港指数日 K。"""

    __tablename__ = "market_index_daily_bar"
    __table_args__ = (
        UniqueConstraint("symbol", "trade_date", name="uq_market_index_daily_bar_symbol_date"),
        Index("ix_market_index_daily_bar_symbol_date", "symbol", "trade_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(ForeignKey("market_index.symbol", ondelete="CASCADE"), nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    open: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False)
    high: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False)
    low: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False)
    close: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False)
    volume: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0)
    turnover: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    source_api: Mapped[str] = mapped_column(String(80), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc)

class IntradayBar(Base):
    """独立保存股票和指数的一分钟数据，缺失开盘价不补造。"""

    __tablename__ = "intraday_bar"
    __table_args__ = (
        UniqueConstraint("instrument_kind", "symbol", "bar_time", name="uq_intraday_bar_kind_symbol_time"),
        Index("ix_intraday_bar_session", "instrument_kind", "symbol", "trade_date", "bar_time"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    instrument_kind: Mapped[str] = mapped_column(String(8), nullable=False)
    symbol: Mapped[str] = mapped_column(String(24), nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    bar_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    open: Mapped[float | None] = mapped_column(Numeric(24, 8))
    high: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False)
    low: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False)
    close: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False)
    volume: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0)
    turnover: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0)
    average: Mapped[float | None] = mapped_column(Numeric(24, 8))
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    volume_unit: Mapped[str] = mapped_column(String(12), nullable=False)
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    source_api: Mapped[str] = mapped_column(String(80), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc)
