"""ORM/data definitions owned by this module; existing physical schema unchanged."""
from __future__ import annotations
from datetime import date,datetime
from decimal import Decimal
from sqlalchemy import BigInteger,Date,DateTime,ForeignKey,Index,Integer,Numeric,String,Text,UniqueConstraint,func
from sqlalchemy.orm import Mapped,mapped_column
from app.platform.database import Base

class SecurityListing(Base):
    __tablename__ = "dim_security_listing"
    instrument_id:Mapped[int]=mapped_column(ForeignKey("dim_instrument.instrument_id",ondelete="RESTRICT"),primary_key=True)
    listing_date:Mapped[date|None]=mapped_column(Date)
    isin:Mapped[str|None]=mapped_column(String(20))
    security_type:Mapped[str|None]=mapped_column(String(80))
    board:Mapped[str|None]=mapped_column(String(80))
    board_lot:Mapped[int|None]=mapped_column(Integer)
    source_api:Mapped[str]=mapped_column(String(100),nullable=False)
    fetched_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,server_default=func.now())
