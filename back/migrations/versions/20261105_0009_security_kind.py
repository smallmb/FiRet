"""Non-destructive typed security classification; do not confuse listed funds and companies."""
from alembic import op
import sqlalchemy as sa
revision="20261105_0009"
down_revision="20261105_0008"
branch_labels=None
depends_on=None

def upgrade():
    op.add_column("dim_instrument",sa.Column(
        "security_kind",sa.String(length=24),nullable=False,server_default="unknown",
        comment="listed company, ETF, leveraged fund, index or unknown",
    ))
    op.execute("UPDATE dim_instrument SET security_kind='index' WHERE instrument_type='index'")
    op.execute("""
        UPDATE dim_instrument SET security_kind='leveraged'
        WHERE market='HK' AND instrument_type='stock'
        AND (name ILIKE '%杠杆%' OR name ILIKE '%做空%' OR name ILIKE '%做多%'
             OR name ILIKE '%每日%倍%' OR name ILIKE '%反向%')
    """)
    op.execute("""
        UPDATE dim_instrument SET security_kind='etf'
        WHERE market='HK' AND instrument_type='stock' AND security_kind='unknown'
        AND (name ILIKE '%ETF%' OR name ILIKE '%基金%' OR name ILIKE '%盈富%'
        OR name ILIKE '%南方恒生%' OR name ILIKE '%恒生中国企业%')
    """)
    op.execute("""
        UPDATE dim_instrument SET security_kind='company'
        WHERE instrument_type='stock' AND security_kind='unknown'
        AND instrument_id IN (SELECT instrument_id FROM dim_company_profile)
    """)
    op.create_index("ix_dim_instrument_security_kind","dim_instrument",["market","security_kind"],unique=False)

def downgrade():
    op.drop_index("ix_dim_instrument_security_kind",table_name="dim_instrument")
    op.drop_column("dim_instrument","security_kind")
