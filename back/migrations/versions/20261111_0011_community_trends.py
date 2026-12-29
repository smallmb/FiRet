"""增加社区趋势名单表，保存来源顺序与采集时间。"""

from alembic import op
import sqlalchemy as sa

revision = "20261111_0011"
down_revision = "20261106_0010"
branch_labels = None
depends_on = None


def upgrade():
    """创建独立名单表，行情事实继续使用既有分市场表。"""
    op.create_table(
        "market_community_trend",
        sa.Column("market", sa.String(8), primary_key=True),
        sa.Column("symbol", sa.String(24), primary_key=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("logo_url", sa.String(500)),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    """回滚本次新增的名单表。"""
    op.drop_table("market_community_trend")
