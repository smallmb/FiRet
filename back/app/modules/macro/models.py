"""ORM/data definitions owned by this module; existing physical schema unchanged."""
import sqlalchemy as sa
from app.platform.database import Base
metadata = Base.metadata

indicator = sa.Table(
    "dim_macro_indicator",
    metadata,
    sa.Column("code", sa.String(48), primary_key=True),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("unit", sa.Text, nullable=False),
    sa.Column("frequency", sa.Text, nullable=False),
    sa.Column("source_api", sa.Text, nullable=False),
)

observation = sa.Table(
    "fact_macro_observation",
    metadata,
    sa.Column("code", sa.ForeignKey("dim_macro_indicator.code"), primary_key=True),
    sa.Column("period_end", sa.Date, primary_key=True),
    sa.Column("period_label", sa.Text, nullable=False),
    sa.Column("value", sa.Numeric(28, 8), nullable=False),
    sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
)
