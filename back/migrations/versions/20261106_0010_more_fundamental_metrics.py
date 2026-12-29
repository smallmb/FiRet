"""Additional verified fundamental metric dictionary definitions (no destructive changes)."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert
revision="20261106_0010"
down_revision="20261105_0009"
branch_labels=None
depends_on=None

def upgrade():
    from app.models.financial_metadata import SPECS
    table=sa.table("dim_financial_metric",
        sa.column("metric_code",sa.String()),
        sa.column("metric_name",sa.String()),
        sa.column("statement_type",sa.String()),
        sa.column("default_unit",sa.String()),
        sa.column("description",sa.Text()),
        sa.column("is_derived",sa.Boolean()),
    )
    rows=[{"metric_code":code,"metric_name":name,"statement_type":section,
           "default_unit":unit,"description":"原始来源字段映射，保留来源口径，缺值不填充",
           "is_derived":False} for code,(name,section,unit) in SPECS.items()]
    stmt=pg_insert(table).values(rows)
    op.get_bind().execute(stmt.on_conflict_do_nothing(index_elements=["metric_code"]))

def downgrade():
    # Do not delete definitions, as imported historical data may reference them.
    pass
