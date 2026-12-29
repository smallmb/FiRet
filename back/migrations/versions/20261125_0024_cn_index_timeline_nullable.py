"""Permit authentic price-only mainland index timelines."""
from alembic import op
revision="20261125_0024"
down_revision="20261125_0023"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("SET LOCAL lock_timeout='5s'")
    for col in ("high","low","volume","turnover"):
        op.alter_column("fact_mainland_index_intraday_bar",col,nullable=True)

def downgrade():
    # Do not invent values to support a downgrade.
    for col in ("high","low","volume","turnover"):
        op.alter_column("fact_mainland_index_intraday_bar",col,nullable=False)
