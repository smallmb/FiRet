"""Create non-destructive company, ownership, technical and sentiment tables."""
from alembic import op
from app.models.business_extensions import CompanyProfile, ShareholderHolding, TechnicalIndicator, TechnicalRating, NewsSentiment

revision = "20261105_0006"
down_revision = "20261105_0005"
branch_labels = None
depends_on = None

TABLES = (CompanyProfile, ShareholderHolding, TechnicalIndicator, TechnicalRating, NewsSentiment)

def upgrade():
    bind = op.get_bind()
    for model in TABLES:
        model.__table__.create(bind=bind, checkfirst=True)

def downgrade():
    bind = op.get_bind()
    for model in reversed(TABLES):
        model.__table__.drop(bind=bind, checkfirst=True)
