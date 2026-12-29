"""Keep unavailable HK timeline OHLC and quantities NULL, never fabricated."""
from alembic import op
import sqlalchemy as sa
revision = "20261124_0014"
down_revision = "20261124_0013"
branch_labels = None
depends_on = None

FIELDS = {
    "fact_hk_stock_daily_bar": ("turnover",),
    "fact_hk_index_daily_bar": ("volume",),
    "fact_hk_stock_intraday_bar": ("high", "low", "volume", "turnover"),
    "fact_hk_index_intraday_bar": ("high", "low", "volume", "turnover"),
}

def upgrade():
    for table, columns in FIELDS.items():
        for column in columns:
            op.alter_column(table, column, nullable=True)

def downgrade():
    # Refuse destructive downgrade while there are genuine missing fields.
    bind = op.get_bind()
    for table, columns in FIELDS.items():
        for column in columns:
            if bind.scalar(sa.text(f"SELECT EXISTS(SELECT 1 FROM {table} WHERE {column} IS NULL)")):
                raise RuntimeError("Cannot restore NOT NULL without fabricating data")
    for table, columns in FIELDS.items():
        for column in columns:
            op.alter_column(table, column, nullable=False)
