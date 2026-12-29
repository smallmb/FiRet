"""新增与日线隔离的一分钟行情存储。"""

from alembic import op

from app.models.market import IntradayBar

revision = "20261105_0002"
down_revision = "20261104_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """只创建新增分钟表，不更改已有日线和报价。"""
    IntradayBar.__table__.create(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    """只回退本次新增的分钟表。"""
    IntradayBar.__table__.drop(bind=op.get_bind(), checkfirst=True)
