"""为公司资料任务领取增加有序索引，避免全表排序。"""

from alembic import op


revision = "20261202_0026"
down_revision = "20261201_0025"
branch_labels = None
depends_on = None


def upgrade():
    """创建与任务领取排序一致的索引。"""
    op.create_index(
        "ix_collector_task_claim_order",
        "collector_task",
        ["next_run_at", "priority", "symbol", "kind"],
    )


def downgrade():
    """删除本次新增的任务领取索引。"""
    op.drop_index("ix_collector_task_claim_order", table_name="collector_task")
