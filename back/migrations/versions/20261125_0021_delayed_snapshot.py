"""Private bounded-delay market snapshots, separate from daily closing facts."""
from alembic import op
from app.models.delayed_snapshot import snapshot
revision="20261125_0021"
down_revision="20261125_0020"
branch_labels=None
depends_on=None
def upgrade():
    snapshot.create(op.get_bind())
def downgrade():
    snapshot.drop(op.get_bind())
