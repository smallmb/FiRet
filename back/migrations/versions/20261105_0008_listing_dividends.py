"""Non-destructive BSE/HK listing details and dividend history."""
from alembic import op
from app.models.market_data_extras import SecurityListing,DividendEvent
revision="20261105_0008"
down_revision="20261105_0007"
branch_labels=None
depends_on=None
MODELS=(SecurityListing,DividendEvent)
def upgrade():
    bind=op.get_bind()
    for model in MODELS:model.__table__.create(bind=bind,checkfirst=True)
def downgrade():
    bind=op.get_bind()
    for model in reversed(MODELS):model.__table__.drop(bind=bind,checkfirst=True)
