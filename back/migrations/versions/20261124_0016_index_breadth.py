"""Dated constituent snapshots and derived index participation."""
from alembic import op
from app.models.market_analysis import INDEX_TABLES
revision="20261124_0016"
down_revision="20261124_0015"
branch_labels=None
depends_on=None
def upgrade():
    for table in INDEX_TABLES:table.create(op.get_bind(),checkfirst=False)
def downgrade():
    for table in reversed(INDEX_TABLES):table.drop(op.get_bind(),checkfirst=False)
