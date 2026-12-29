"""ORM/data definitions owned by this module; existing physical schema unchanged."""
from __future__ import annotations
from datetime import date,datetime
from decimal import Decimal
from sqlalchemy import BigInteger,Date,DateTime,ForeignKey,Index,Integer,Numeric,String,Text,UniqueConstraint,func
from sqlalchemy.orm import Mapped,mapped_column
from app.platform.database import Base

class DividendEvent(Base):
    __tablename__="fact_dividend_event"
    __table_args__=(
        UniqueConstraint("instrument_id","event_hash",name="uq_dividend_security_hash"),
        Index("ix_dividend_security_exdate","instrument_id","ex_date"),
    )
    event_id:Mapped[int]=mapped_column(BigInteger,primary_key=True,autoincrement=True)
    instrument_id:Mapped[int]=mapped_column(ForeignKey("dim_instrument.instrument_id",ondelete="RESTRICT"),nullable=False)
    event_hash:Mapped[str]=mapped_column(String(64),nullable=False)
    report_period:Mapped[date|None]=mapped_column(Date)
    announced_on:Mapped[date|None]=mapped_column(Date)
    ex_date:Mapped[date|None]=mapped_column(Date)
    record_date:Mapped[date|None]=mapped_column(Date)
    payable_on:Mapped[date|None]=mapped_column(Date)
    distribution_type:Mapped[str|None]=mapped_column(String(64))
    cash_dividend_per_share:Mapped[Decimal|None]=mapped_column(Numeric(26,8))
    currency:Mapped[str|None]=mapped_column(String(8))
    raw_description:Mapped[str|None]=mapped_column(Text)
    source_api:Mapped[str]=mapped_column(String(100),nullable=False)
    fetched_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,server_default=func.now())
