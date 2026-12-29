"""保存公开社区趋势名单及其采集时点，报价仍使用独立行情表。"""

from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.database import Base


class CommunityTrend(Base):
    """每个市场原子替换一组公开名单，避免前端出现部分新旧排名。"""

    __tablename__ = "market_community_trend"
    market: Mapped[str] = mapped_column(String(8), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(24), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    logo_url: Mapped[str | None] = mapped_column(String(500))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
