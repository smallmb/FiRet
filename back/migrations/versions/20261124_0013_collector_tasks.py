"""Add durable fundamental collector task queue; no existing data is rewritten."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = "20261124_0013"
down_revision = "20261111_0012"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "collector_task",
        sa.Column("symbol", sa.String(32), primary_key=True),
        sa.Column("kind", sa.String(32), primary_key=True),
        sa.Column("market", sa.String(8), nullable=False),
        sa.Column("priority", sa.Integer, nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("rows_written", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("lease_token", UUID(as_uuid=True)),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("last_started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("last_success_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.Text),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('pending','running','retry','done','empty','dead')", name="ck_collector_task_status"),
        sa.CheckConstraint("attempts >= 0 AND rows_written >= 0", name="ck_collector_task_counts"),
        sa.CheckConstraint("(status = 'running' AND lease_token IS NOT NULL AND lease_until IS NOT NULL) OR (status <> 'running' AND lease_token IS NULL AND lease_until IS NULL)", name="ck_collector_task_lease"),
    )
    op.create_index("ix_collector_task_due", "collector_task", ["status", "next_run_at", "priority"])
    op.create_index("ix_collector_task_lease", "collector_task", ["status", "lease_until"])


def downgrade():
    op.drop_table("collector_task")
