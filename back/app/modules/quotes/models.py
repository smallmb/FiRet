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

class _QuoteColumns:
    """复用各市场最新报价事实中的共同指标字段。"""

    as_of: Mapped[str | None] = mapped_column(String(40), comment="数据源提供的行情时间。")
    price: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, comment="最新成交价或指数点位。")
    change: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, default=0, comment="相对前收盘的变动值。")
    change_percent: Mapped[float] = mapped_column(Numeric(16, 8), nullable=False, default=0, comment="相对前收盘的涨跌幅百分比。")
    volume: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0, comment="当日成交量。")
    turnover: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0, comment="当日成交额。")
    provider: Mapped[str] = mapped_column(String(80), nullable=False, comment="行情数据提供方。")
    source_api: Mapped[str] = mapped_column(String(80), nullable=False, comment="行情来源接口标识。")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc, index=True, comment="本系统采集时间。")

class _StockQuoteColumns(_QuoteColumns):
    """补充股票报价独有的 OHLC 和成交量单位。"""

    open: Mapped[float | None] = mapped_column(Numeric(24, 8), comment="当日开盘价。")
    high: Mapped[float | None] = mapped_column(Numeric(24, 8), comment="当日最高价。")
    low: Mapped[float | None] = mapped_column(Numeric(24, 8), comment="当日最低价。")
    previous_close: Mapped[float | None] = mapped_column(Numeric(24, 8), comment="前一交易日收盘价。")
    volume_unit: Mapped[str] = mapped_column(String(12), nullable=False, default="share", comment="成交量单位。")

class AStockQuote(_StockQuoteColumns, Base):
    """保存 A 股最近一次成功采集的报价事实。"""

    __tablename__ = "fact_a_stock_quote"
    __table_args__ = {"comment": "A 股最新报价事实表，每只股票保留最新成功采集的一条记录。"}

    symbol: Mapped[str] = mapped_column(ForeignKey("dim_a_stock.symbol", ondelete="CASCADE"), primary_key=True, comment="关联 A 股维度。")

class HKStockQuote(_StockQuoteColumns, Base):
    """保存港股最近一次成功采集的报价事实。"""

    __tablename__ = "fact_hk_stock_quote"
    __table_args__ = {"comment": "港股最新报价事实表，每只股票保留最新成功采集的一条记录。"}

    symbol: Mapped[str] = mapped_column(ForeignKey("dim_hk_stock.symbol", ondelete="CASCADE"), primary_key=True, comment="关联港股维度。")

class MainlandIndexQuote(_QuoteColumns, Base):
    """保存中国大陆指数最近一次成功采集的报价事实。"""

    __tablename__ = "fact_mainland_index_quote"
    __table_args__ = {"comment": "中国大陆指数最新报价事实表，每只指数保留最新成功采集的一条记录。"}

    symbol: Mapped[str] = mapped_column(ForeignKey("dim_mainland_index.symbol", ondelete="CASCADE"), primary_key=True, comment="关联大陆指数维度。")

class HKIndexQuote(_QuoteColumns, Base):
    """保存中国香港指数最近一次成功采集的报价事实。"""

    __tablename__ = "fact_hk_index_quote"
    __table_args__ = {"comment": "中国香港指数最新报价事实表，每只指数保留最新成功采集的一条记录。"}

    symbol: Mapped[str] = mapped_column(ForeignKey("dim_hk_index.symbol", ondelete="CASCADE"), primary_key=True, comment="关联香港指数维度。")

class _StockDailyBarColumns:
    """复用 A 股和港股日 K 事实中的共同字段。"""

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, comment="日 K 事实记录主键。")
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, comment="交易日期。")
    adjust_mode: Mapped[str] = mapped_column(String(8), nullable=False, default="none", comment="价格复权方式。")
    open: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, comment="开盘价。")
    high: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, comment="最高价。")
    low: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, comment="最低价。")
    close: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, comment="收盘价。")
    volume: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0, comment="成交量。")
    turnover: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0, comment="成交额。")
    currency: Mapped[str] = mapped_column(String(8), nullable=False, comment="价格和成交额币种。")
    volume_unit: Mapped[str] = mapped_column(String(12), nullable=False, default="share", comment="成交量单位。")
    provider: Mapped[str] = mapped_column(String(80), nullable=False, comment="行情数据提供方。")
    source_api: Mapped[str] = mapped_column(String(80), nullable=False, comment="行情来源接口标识。")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc, comment="本系统采集或更新该行的时间。")

class AStockDailyBar(_StockDailyBarColumns, Base):
    """保存 A 股分市场日 K 事实。"""

    __tablename__ = "fact_a_stock_daily_bar"
    __table_args__ = (
        UniqueConstraint("symbol", "trade_date", "adjust_mode", name="uq_fact_a_stock_daily_symbol_date_adjust"),
        Index("ix_fact_a_stock_daily_symbol_date", "symbol", "trade_date"),
        {"comment": "A 股日 K 事实表，以股票、交易日和复权口径保证唯一。"},
    )

    symbol: Mapped[str] = mapped_column(ForeignKey("dim_a_stock.symbol", ondelete="CASCADE"), nullable=False, comment="关联 A 股维度。")

class HKStockDailyBar(_StockDailyBarColumns, Base):
    """保存港股分市场日 K 事实。"""

    turnover: Mapped[float | None] = mapped_column(Numeric(28, 4), nullable=True)

    __tablename__ = "fact_hk_stock_daily_bar"
    __table_args__ = (
        UniqueConstraint("symbol", "trade_date", "adjust_mode", name="uq_fact_hk_stock_daily_symbol_date_adjust"),
        Index("ix_fact_hk_stock_daily_symbol_date", "symbol", "trade_date"),
        {"comment": "港股日 K 事实表，以股票、交易日和复权口径保证唯一。"},
    )

    symbol: Mapped[str] = mapped_column(ForeignKey("dim_hk_stock.symbol", ondelete="CASCADE"), nullable=False, comment="关联港股维度。")

class _IndexDailyBarColumns:
    """复用大陆指数和香港指数日 K 事实字段。"""

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, comment="指数日 K 事实记录主键。")
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, comment="交易日期。")
    open: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, comment="开盘点位。")
    high: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, comment="最高点位。")
    low: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, comment="最低点位。")
    close: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, comment="收盘点位。")
    volume: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0, comment="成交量。")
    turnover: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0, comment="成交额。")
    currency: Mapped[str] = mapped_column(String(8), nullable=False, comment="数据源提供的币种或指数单位。")
    provider: Mapped[str] = mapped_column(String(80), nullable=False, comment="行情数据提供方。")
    source_api: Mapped[str] = mapped_column(String(80), nullable=False, comment="行情来源接口标识。")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc, comment="本系统采集或更新该行的时间。")

class MainlandIndexDailyBar(_IndexDailyBarColumns, Base):
    """保存中国大陆指数日 K 事实。"""

    __tablename__ = "fact_mainland_index_daily_bar"
    __table_args__ = (
        UniqueConstraint("symbol", "trade_date", name="uq_fact_mainland_index_daily_symbol_date"),
        Index("ix_fact_mainland_index_daily_symbol_date", "symbol", "trade_date"),
        {"comment": "中国大陆指数日 K 事实表，以指数和交易日保证唯一。"},
    )

    symbol: Mapped[str] = mapped_column(ForeignKey("dim_mainland_index.symbol", ondelete="CASCADE"), nullable=False, comment="关联大陆指数维度。")

class HKIndexDailyBar(_IndexDailyBarColumns, Base):
    """保存中国香港指数日 K 事实。"""

    volume: Mapped[float | None] = mapped_column(Numeric(28, 4), nullable=True)

    __tablename__ = "fact_hk_index_daily_bar"
    __table_args__ = (
        UniqueConstraint("symbol", "trade_date", name="uq_fact_hk_index_daily_symbol_date"),
        Index("ix_fact_hk_index_daily_symbol_date", "symbol", "trade_date"),
        {"comment": "中国香港指数日 K 事实表，以指数和交易日保证唯一。"},
    )

    symbol: Mapped[str] = mapped_column(ForeignKey("dim_hk_index.symbol", ondelete="CASCADE"), nullable=False, comment="关联香港指数维度。")

class _IntradayBarColumns:
    """复用四类资产的一分钟行情字段。"""

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, comment="分钟事实记录主键。")
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, comment="交易日期。")
    bar_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, comment="分钟行情时间戳。")
    open: Mapped[float | None] = mapped_column(Numeric(24, 8), comment="分钟开盘价或点位。")
    high: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, comment="分钟最高价或点位。")
    low: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, comment="分钟最低价或点位。")
    close: Mapped[float] = mapped_column(Numeric(24, 8), nullable=False, comment="分钟收盘价或点位。")
    volume: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0, comment="分钟成交量。")
    turnover: Mapped[float] = mapped_column(Numeric(28, 4), nullable=False, default=0, comment="分钟成交额。")
    average: Mapped[float | None] = mapped_column(Numeric(24, 8), comment="来源提供的分钟均价。")
    currency: Mapped[str] = mapped_column(String(8), nullable=False, comment="币种或指数单位。")
    volume_unit: Mapped[str] = mapped_column(String(12), nullable=False, comment="成交量单位。")
    provider: Mapped[str] = mapped_column(String(80), nullable=False, comment="行情数据提供方。")
    source_api: Mapped[str] = mapped_column(String(80), nullable=False, comment="行情来源接口标识。")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc, comment="本系统采集或更新该行的时间。")

def _intraday_constraints(table_label: str) -> tuple:
    """为分钟事实表创建幂等唯一约束与按日查询索引。"""
    return (
        UniqueConstraint("symbol", "bar_time", name=f"uq_{table_label}_symbol_time"),
        Index(f"ix_{table_label}_symbol_date_time", "symbol", "trade_date", "bar_time"),
    )

class AStockIntradayBar(_IntradayBarColumns, Base):
    """保存 A 股分钟级行情事实。"""

    __tablename__ = "fact_a_stock_intraday_bar"
    __table_args__ = (
        *_intraday_constraints("fact_a_stock_intraday"),
        Index("ix_fact_a_stock_intraday_trade_date", "trade_date"),
        {"comment": "A 股分钟行情事实表，按股票和分钟时间去重。"},
    )

    symbol: Mapped[str] = mapped_column(ForeignKey("dim_a_stock.symbol", ondelete="CASCADE"), nullable=False, comment="关联 A 股维度。")

class HKStockIntradayBar(_IntradayBarColumns, Base):
    """保存港股分钟级行情事实。"""

    high: Mapped[float | None] = mapped_column(Numeric(24, 8), nullable=True)
    low: Mapped[float | None] = mapped_column(Numeric(24, 8), nullable=True)
    volume: Mapped[float | None] = mapped_column(Numeric(28, 4), nullable=True)
    turnover: Mapped[float | None] = mapped_column(Numeric(28, 4), nullable=True)

    __tablename__ = "fact_hk_stock_intraday_bar"
    __table_args__ = (
        *_intraday_constraints("fact_hk_stock_intraday"),
        Index("ix_fact_hk_stock_intraday_trade_date", "trade_date"),
        {"comment": "港股分钟行情事实表，按股票和分钟时间去重。"},
    )

    symbol: Mapped[str] = mapped_column(ForeignKey("dim_hk_stock.symbol", ondelete="CASCADE"), nullable=False, comment="关联港股维度。")

class MainlandIndexIntradayBar(_IntradayBarColumns, Base):
    """保存中国大陆指数分钟级行情事实。"""

    # A price-only timeline must not manufacture OHLC or volume.
    high: Mapped[float | None] = mapped_column(Numeric(24, 8), nullable=True)
    low: Mapped[float | None] = mapped_column(Numeric(24, 8), nullable=True)
    volume: Mapped[float | None] = mapped_column(Numeric(28, 4), nullable=True)
    turnover: Mapped[float | None] = mapped_column(Numeric(28, 4), nullable=True)

    __tablename__ = "fact_mainland_index_intraday_bar"
    __table_args__ = (*_intraday_constraints("fact_mainland_index_intraday"), {"comment": "中国大陆指数分钟行情事实表，按指数和分钟时间去重。"})

    symbol: Mapped[str] = mapped_column(ForeignKey("dim_mainland_index.symbol", ondelete="CASCADE"), nullable=False, comment="关联大陆指数维度。")

class HKIndexIntradayBar(_IntradayBarColumns, Base):
    """保存中国香港指数分钟级行情事实。"""

    high: Mapped[float | None] = mapped_column(Numeric(24, 8), nullable=True)
    low: Mapped[float | None] = mapped_column(Numeric(24, 8), nullable=True)
    volume: Mapped[float | None] = mapped_column(Numeric(28, 4), nullable=True)
    turnover: Mapped[float | None] = mapped_column(Numeric(28, 4), nullable=True)

    __tablename__ = "fact_hk_index_intraday_bar"
    __table_args__ = (*_intraday_constraints("fact_hk_index_intraday"), {"comment": "中国香港指数分钟行情事实表，按指数和分钟时间去重。"})

    symbol: Mapped[str] = mapped_column(ForeignKey("dim_hk_index.symbol", ondelete="CASCADE"), nullable=False, comment="关联香港指数维度。")
