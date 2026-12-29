"""Optional Fuyao source and durable progress."""
from alembic import op
from app.models.fuyao import TABLES
revision="20261125_0022"
down_revision="20261125_0021"
branch_labels=None
depends_on=None
def upgrade():
    for table in TABLES:table.create(op.get_bind())
def downgrade():
    for table in reversed(TABLES):table.drop(op.get_bind())
