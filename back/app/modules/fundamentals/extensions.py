"""ORM/data definitions owned by this module; existing physical schema unchanged."""
from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import BigInteger, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from app.platform.database import Base

class CompanyProfile(Base):
    __tablename__ = "dim_company_profile"
    instrument_id: Mapped[int] = mapped_column(ForeignKey("dim_instrument.instrument_id"), primary_key=True)
    legal_name: Mapped[str | None] = mapped_column(String(300))
    english_name: Mapped[str | None] = mapped_column(String(300))
    website: Mapped[str | None] = mapped_column(Text)
    founded_on: Mapped[date | None] = mapped_column(Date)
    headquarters: Mapped[str | None] = mapped_column(String(500))
    industry: Mapped[str | None] = mapped_column(String(160))
    employee_count: Mapped[int | None] = mapped_column(Integer)
    description: Mapped[str | None] = mapped_column(Text)
    source_api: Mapped[str] = mapped_column(String(100), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

class ShareholderHolding(Base):
    __tablename__ = "fact_shareholder_holding"
    __table_args__ = (
        UniqueConstraint("instrument_id","report_date","holder_name","source_api",name="uq_holder_period_name_source"),
        Index("ix_holder_security_report","instrument_id","report_date"),
    )
    holding_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("dim_instrument.instrument_id"), nullable=False)
    report_date: Mapped[date] = mapped_column(Date, nullable=False)
    holder_name: Mapped[str] = mapped_column(String(300), nullable=False)
    shares: Mapped[Decimal | None] = mapped_column(Numeric(32,4))
    holding_percent: Mapped[Decimal | None] = mapped_column(Numeric(14,6))
    source_api: Mapped[str] = mapped_column(String(100), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
