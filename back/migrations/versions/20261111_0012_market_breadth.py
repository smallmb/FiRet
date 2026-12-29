"""增加真实市场广度计算快照。"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261111_0012"
down_revision = "20261111_0011"
branch_labels = None
depends_on = None


def upgrade():
    """独立保存计算结果及其时点。"""
    op.create_table(
        "market_breadth_snapshot",
        sa.Column("market", sa.String(8), primary_key=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    """回滚新增快照表。"""
    op.drop_table("market_breadth_snapshot")
