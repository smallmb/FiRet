"""ORM/data definitions owned by this module; existing physical schema unchanged."""
from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import BigInteger, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from app.platform.database import Base

class NewsSentiment(Base):
    __tablename__ = "fact_news_sentiment"
    __table_args__ = (
        UniqueConstraint("article_id","model_name","prompt_version",name="uq_news_sentiment_article_model_prompt"),
        CheckConstraint("sentiment_label IN ('positive','neutral','negative')",name="ck_news_sentiment_label"),
        CheckConstraint("confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",name="ck_news_sentiment_confidence"),
    )
    sentiment_id: Mapped[int] = mapped_column(BigInteger,primary_key=True,autoincrement=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("fact_news_article.article_id",ondelete="CASCADE"),nullable=False)
    model_name: Mapped[str] = mapped_column(String(100),nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40),nullable=False)
    sentiment_label: Mapped[str] = mapped_column(String(12),nullable=False)
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(8,6))
    evidence: Mapped[str | None] = mapped_column(Text)
    analyzed_text_scope: Mapped[str] = mapped_column(String(16),nullable=False)
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now(),nullable=False)
