"""按原始结构创建行业分类和宏观指标表。"""

import sqlalchemy as sa
from alembic import op


revision = "20261124_0015"
down_revision = "20261124_0014"
branch_labels = None
depends_on = None


# 用独立元数据固定本迁移当时的结构，避免后续模型扩展改写历史迁移结果。
migration_metadata = sa.MetaData()
sa.Table(
    "dim_instrument",
    migration_metadata,
    sa.Column("instrument_id", sa.BigInteger, primary_key=True),
)
scheme = sa.Table(
    "dim_industry_scheme",
    migration_metadata,
    sa.Column("scheme_code", sa.String(48), primary_key=True),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("source", sa.Text, nullable=False),
)
industry = sa.Table(
    "dim_industry",
    migration_metadata,
    sa.Column("industry_id", sa.BigInteger, primary_key=True, autoincrement=True),
    sa.Column(
        "scheme_code",
        sa.ForeignKey("dim_industry_scheme.scheme_code"),
        nullable=False,
    ),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("parent_id", sa.ForeignKey("dim_industry.industry_id")),
    sa.UniqueConstraint("scheme_code", "name"),
)
membership = sa.Table(
    "rel_instrument_industry",
    migration_metadata,
    sa.Column(
        "instrument_id",
        sa.ForeignKey("dim_instrument.instrument_id"),
        primary_key=True,
    ),
    sa.Column(
        "scheme_code",
        sa.ForeignKey("dim_industry_scheme.scheme_code"),
        primary_key=True,
    ),
    sa.Column(
        "industry_id",
        sa.ForeignKey("dim_industry.industry_id"),
        nullable=False,
    ),
    sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("source_api", sa.Text, nullable=False),
    sa.Index("ix_instrument_industry_members", "industry_id"),
)
mapping = sa.Table(
    "rel_industry_mapping",
    migration_metadata,
    sa.Column(
        "source_id",
        sa.ForeignKey("dim_industry.industry_id"),
        primary_key=True,
    ),
    sa.Column(
        "target_id",
        sa.ForeignKey("dim_industry.industry_id"),
        primary_key=True,
    ),
    sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
)
daily = sa.Table(
    "fact_industry_daily",
    migration_metadata,
    sa.Column(
        "industry_id",
        sa.ForeignKey("dim_industry.industry_id"),
        primary_key=True,
    ),
    sa.Column("trade_date", sa.Date, primary_key=True),
    sa.Column("payload", sa.JSON, nullable=False),
    sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
)
indicator = sa.Table(
    "dim_macro_indicator",
    migration_metadata,
    sa.Column("code", sa.String(48), primary_key=True),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("unit", sa.Text, nullable=False),
    sa.Column("frequency", sa.Text, nullable=False),
    sa.Column("source_api", sa.Text, nullable=False),
)
observation = sa.Table(
    "fact_macro_observation",
    migration_metadata,
    sa.Column("code", sa.ForeignKey("dim_macro_indicator.code"), primary_key=True),
    sa.Column("period_end", sa.Date, primary_key=True),
    sa.Column("period_label", sa.Text, nullable=False),
    sa.Column("value", sa.Numeric(28, 8), nullable=False),
    sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
)
tables = (scheme, industry, membership, mapping, daily, indicator, observation)


def upgrade():
    for table in tables:
        table.create(op.get_bind(), checkfirst=False)


def downgrade():
    for table in reversed(tables):
        table.drop(op.get_bind(), checkfirst=False)
