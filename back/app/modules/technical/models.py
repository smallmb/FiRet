"""ORM/data definitions owned by this module; existing physical schema unchanged."""
from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import BigInteger, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from app.platform.database import Base

class TechnicalIndicator(Base):
    __tablename__ = "fact_technical_indicator"
    __table_args__ = (
        UniqueConstraint("instrument_id","as_of","interval","adjust_mode","indicator_code",name="uq_tech_instr_date_interval_adjust_code"),
        Index("ix_tech_indicator_latest","instrument_id","interval","as_of"),
        CheckConstraint("signal IN (-1,0,1)",name="ck_tech_indicator_signal"),
    )
    result_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("dim_instrument.instrument_id"),nullable=False)
    as_of: Mapped[date] = mapped_column(Date,nullable=False)
    interval: Mapped[str] = mapped_column(String(8),nullable=False)
    adjust_mode: Mapped[str] = mapped_column(String(8),nullable=False)
    indicator_code: Mapped[str] = mapped_column(String(40),nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(26,10),nullable=False)
    signal: Mapped[int] = mapped_column(Integer,nullable=False)
    calculation_version: Mapped[str] = mapped_column(String(32),nullable=False,default="v1")
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now(),nullable=False)

class TechnicalRating(Base):
    __tablename__ = "fact_technical_rating"
    __table_args__ = (
        UniqueConstraint("instrument_id","as_of","interval","adjust_mode",name="uq_tech_rating_instr_period_adjust"),
        Index("ix_tech_rating_latest","instrument_id","interval","as_of"),
    )
    rating_id: Mapped[int] = mapped_column(BigInteger,primary_key=True,autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("dim_instrument.instrument_id"),nullable=False)
    as_of: Mapped[date] = mapped_column(Date,nullable=False)
    interval: Mapped[str] = mapped_column(String(8),nullable=False)
    adjust_mode: Mapped[str] = mapped_column(String(8),nullable=False)
    oscillator_buy: Mapped[int] = mapped_column(Integer,nullable=False)
    oscillator_neutral: Mapped[int] = mapped_column(Integer,nullable=False)
    oscillator_sell: Mapped[int] = mapped_column(Integer,nullable=False)
    ma_buy: Mapped[int] = mapped_column(Integer,nullable=False)
    ma_neutral: Mapped[int] = mapped_column(Integer,nullable=False)
    ma_sell: Mapped[int] = mapped_column(Integer,nullable=False)
    overall_buy: Mapped[int] = mapped_column(Integer,nullable=False)
    overall_neutral: Mapped[int] = mapped_column(Integer,nullable=False)
    overall_sell: Mapped[int] = mapped_column(Integer,nullable=False)
    overall_score: Mapped[Decimal] = mapped_column(Numeric(10,6),nullable=False)
    calculation_version: Mapped[str] = mapped_column(String(32),nullable=False,default="v1")
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now(),nullable=False)
