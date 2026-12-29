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

class FinancialReport(Base):
    """保存财务报告的报告期、披露时间和来源元数据。"""

    __tablename__ = "fact_financial_report"
    __table_args__ = (
        UniqueConstraint(
            "instrument_id", "report_period", "report_type", "statement_scope", "source", "revision_no",
            name="uq_fin_report_instr_period_type_scope_source_rev",
        ),
        Index("ix_financial_report_instrument_period", "instrument_id", "report_period"),
        {"comment": "财务报告事实表，保存报告期、披露信息、币种和可追溯来源。"},
    )

    report_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment="财务报告记录主键。")
    instrument_id: Mapped[int] = mapped_column(ForeignKey("dim_instrument.instrument_id", ondelete="RESTRICT"), nullable=False, comment="关联统一证券维度。")
    report_period: Mapped[date] = mapped_column(Date, nullable=False, comment="财务数据所属报告期截止日期。")
    report_type: Mapped[str] = mapped_column(String(24), nullable=False, comment="报告类型，例如年报、中报或季度报告。")
    statement_scope: Mapped[str] = mapped_column(String(16), nullable=False, default="consolidated", comment="报表口径，例如合并报表或母公司报表。")
    disclosure_date: Mapped[date | None] = mapped_column(Date, comment="公司正式披露报告的日期。")
    currency: Mapped[str | None] = mapped_column(String(8), comment="报告主要币种；未知或不适用时为空。")
    revision_no: Mapped[int] = mapped_column(nullable=False, default=1, comment="同一报告期的修订版本序号。")
    source: Mapped[str] = mapped_column(String(80), nullable=False, comment="报告元数据来源。")
    source_report_id: Mapped[str | None] = mapped_column(String(120), comment="来源系统中的报告或公告标识。")
    source_url: Mapped[str | None] = mapped_column(Text, comment="可追溯到原始报告或公告的链接。")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc, comment="本系统获取报告元数据的时间。")

class FinancialMetricDefinition(Base):
    """维护可复用的财务指标代码、名称和单位定义。"""

    __tablename__ = "dim_financial_metric"
    __table_args__ = {"comment": "财务指标字典表，统一营业收入、利润、资产和每股收益等指标口径。"}

    metric_code: Mapped[str] = mapped_column(String(64), primary_key=True, comment="稳定的财务指标代码。")
    metric_name: Mapped[str] = mapped_column(String(120), nullable=False, comment="财务指标中文名称。")
    statement_type: Mapped[str] = mapped_column(String(24), nullable=False, comment="指标所属报表类别，例如利润表、资产负债表或现金流量表。")
    default_unit: Mapped[str] = mapped_column(String(24), nullable=False, comment="该指标的标准单位，例如 CNY、股或百分比。")
    description: Mapped[str | None] = mapped_column(Text, comment="指标口径和计算说明。")
    is_derived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, comment="是否由其他原始财务字段计算得到。")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), comment="指标定义创建时间。")

class FinancialMetricValue(Base):
    """保存财务报告中每个标准指标的来源值。"""

    __tablename__ = "fact_financial_metric"
    __table_args__ = (
        UniqueConstraint("report_id", "metric_code", "segment_code", name="uq_financial_metric_report_metric_segment"),
        Index("ix_financial_metric_code_report", "metric_code", "report_id"),
        {"comment": "财务指标事实表，以报告、指标代码和分部口径唯一保存财务数值。"},
    )

    metric_value_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment="财务指标数值记录主键。")
    report_id: Mapped[int] = mapped_column(ForeignKey("fact_financial_report.report_id", ondelete="CASCADE"), nullable=False, comment="关联财务报告元数据。")
    metric_code: Mapped[str] = mapped_column(ForeignKey("dim_financial_metric.metric_code", ondelete="RESTRICT"), nullable=False, comment="关联标准财务指标代码。")
    metric_value: Mapped[Decimal] = mapped_column(Numeric(32, 8), nullable=False, comment="按来源口径记录的财务指标数值。")
    reported_unit: Mapped[str] = mapped_column(String(24), nullable=False, comment="来源实际使用的数值单位。")
    reported_currency: Mapped[str | None] = mapped_column(String(8), comment="该指标数值对应的币种。")
    segment_code: Mapped[str] = mapped_column(String(64), nullable=False, default="consolidated", comment="业务分部代码；整体口径使用 consolidated。")
    segment_name: Mapped[str | None] = mapped_column(String(120), comment="来源披露的业务分部名称。")
    source_label: Mapped[str | None] = mapped_column(String(120), comment="来源数据中的原始字段名称。")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc, comment="本系统获取或更新该指标数值的时间。")

class DailyValuation(Base):
    """按交易日保存市值、估值倍数和股息率。"""

    __tablename__ = "fact_valuation_daily"
    __table_args__ = (
        UniqueConstraint("instrument_id", "trade_date", name="uq_valuation_daily_instrument_date"),
        Index("ix_valuation_daily_date", "trade_date"),
        {"comment": "每日估值事实表，单独保存随市场价格变化的市值、PE、PB、PS 和股息率。"},
    )

    valuation_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment="每日估值记录主键。")
    instrument_id: Mapped[int] = mapped_column(ForeignKey("dim_instrument.instrument_id", ondelete="RESTRICT"), nullable=False, comment="关联统一证券维度。")
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, comment="该估值记录对应的交易日期。")
    market_cap: Mapped[Decimal | None] = mapped_column(Numeric(32, 4), comment="总市值，币种由 currency 指定。")
    float_market_cap: Mapped[Decimal | None] = mapped_column(Numeric(32, 4), comment="流通市值，币种由 currency 指定。")
    pe_ttm: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), comment="市盈率 TTM。")
    pb: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), comment="市净率。")
    ps_ttm: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), comment="市销率 TTM。")
    dividend_yield_percent: Mapped[Decimal | None] = mapped_column(Numeric(16, 8), comment="股息收益率百分数值，例如 2.5 表示 2.5%。")
    total_shares: Mapped[Decimal | None] = mapped_column(Numeric(32, 4), comment="总股本，单位为股。")
    float_shares: Mapped[Decimal | None] = mapped_column(Numeric(32, 4), comment="流通股本，单位为股。")
    currency: Mapped[str] = mapped_column(String(8), nullable=False, comment="市值字段使用的币种代码。")
    source: Mapped[str] = mapped_column(String(80), nullable=False, comment="估值数据来源。")
    source_api: Mapped[str] = mapped_column(String(80), nullable=False, comment="估值数据使用的接口标识。")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now_utc, comment="本系统获取或更新估值数据的时间。")
