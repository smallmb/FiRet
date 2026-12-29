"""ORM/data definitions owned by this module; existing physical schema unchanged."""
from __future__ import annotations
from datetime import date, datetime, timezone
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.platform.database import Base

def _now_utc() -> datetime:
    """为新写入的数据生成带时区的 UTC 时间。"""
    return datetime.now(timezone.utc)
