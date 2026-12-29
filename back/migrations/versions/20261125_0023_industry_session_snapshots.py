"""为板块行业统计保存午盘和收盘两个时段快照。"""

from alembic import op
import sqlalchemy as sa


revision = "20261125_0023"
down_revision = "20261125_0022"
branch_labels = None
depends_on = None


def upgrade():
    """增加交易时段字段，并将其纳入事实表主键。"""
    op.add_column(
        "fact_industry_daily",
        sa.Column(
            "session_code",
            sa.String(8),
            nullable=False,
            server_default="PM",
            comment="统计快照所属交易时段：AM 为午盘，PM 为收盘。",
        ),
    )
    bind = op.get_bind()
    primary_key = sa.inspect(bind).get_pk_constraint("fact_industry_daily")["name"]
    op.drop_constraint(primary_key, "fact_industry_daily", type_="primary")
    op.create_primary_key(
        "pk_fact_industry_daily",
        "fact_industry_daily",
        ["industry_id", "trade_date", "session_code"],
    )
    op.create_check_constraint(
        "ck_fact_industry_daily_session_code",
        "fact_industry_daily",
        "session_code IN ('AM', 'PM')",
    )


def downgrade():
    """移除时段快照能力并恢复原日粒度主键。"""
    op.drop_constraint(
        "ck_fact_industry_daily_session_code",
        "fact_industry_daily",
        type_="check",
    )
    op.drop_constraint("pk_fact_industry_daily", "fact_industry_daily", type_="primary")
    op.create_primary_key(
        "fact_industry_daily_pkey",
        "fact_industry_daily",
        ["industry_id", "trade_date"],
    )
    op.drop_column("fact_industry_daily", "session_code")
