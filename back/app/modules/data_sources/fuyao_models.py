import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from app.platform.database import Base
M=Base.metadata
task=sa.Table("collector_fuyao_task",M,
 sa.Column("capability",sa.String(24),primary_key=True),sa.Column("symbol",sa.String(32),primary_key=True),
 sa.Column("priority",sa.Integer,nullable=False,server_default="100"),
 sa.Column("next_run_at",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
 sa.Column("status",sa.String(16),nullable=False,server_default="pending"),
 sa.Column("attempts",sa.Integer,nullable=False,server_default="0"),sa.Column("cursor",sa.Text),
 sa.Column("last_success_at",sa.DateTime(timezone=True)),sa.Column("last_error",sa.String(64)),
 sa.Column("rows_written",sa.BigInteger,nullable=False,server_default="0"),
 sa.Index("ix_fuyao_due","capability","next_run_at","priority"))
raw=sa.Table("fact_fuyao_observation",M,
 sa.Column("capability",sa.String(24),primary_key=True),sa.Column("symbol",sa.String(32),primary_key=True),
 sa.Column("observed_at",sa.DateTime(timezone=True)),sa.Column("fetched_at",sa.DateTime(timezone=True),nullable=False),
 sa.Column("payload",JSONB,nullable=False))
TABLES=(task,raw)
