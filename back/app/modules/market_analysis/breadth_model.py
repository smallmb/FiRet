"""保存由真实报价和历史日线计算的市场广度快照。"""

from datetime import datetime
from sqlalchemy import DateTime, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.platform.database import Base


class MarketBreadthSnapshot(Base):
    """API 读取最近一次成功计算，避免页面请求扫描全市场历史。"""

    __tablename__ = "market_breadth_snapshot"
    market: Mapped[str] = mapped_column(String(8), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
