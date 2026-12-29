"""Private capture batches; only elapsed batches may be read by public services."""
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from app.platform.database import Base
snapshot=sa.Table("fact_market_delayed_snapshot",Base.metadata,
 sa.Column("batch_id",sa.BigInteger,primary_key=True,autoincrement=True),
 sa.Column("market",sa.String(8),nullable=False),
 sa.Column("trade_date",sa.Date,nullable=False),
 sa.Column("started_at",sa.DateTime(timezone=True),nullable=False),
 sa.Column("finished_at",sa.DateTime(timezone=True),nullable=False),
 sa.Column("publish_at",sa.DateTime(timezone=True),nullable=False),
 sa.Column("source_min_at",sa.DateTime(timezone=True),nullable=False),
 sa.Column("source_max_at",sa.DateTime(timezone=True),nullable=False),
 sa.Column("universe_count",sa.Integer,nullable=False),
 sa.Column("requested_count",sa.Integer,nullable=False),
 sa.Column("row_count",sa.Integer,nullable=False),
 sa.Column("payload",JSONB,nullable=False),
 sa.CheckConstraint("market IN ('CN','HKEX')"),
 sa.CheckConstraint("finished_at >= started_at AND publish_at >= finished_at + interval '15 minutes' AND source_max_at <= finished_at AND source_min_at <= source_max_at"),
 sa.CheckConstraint("universe_count >= requested_count AND requested_count >= row_count AND row_count > 0"),
 sa.Index("ix_delayed_market_publish","market","trade_date","publish_at"))
