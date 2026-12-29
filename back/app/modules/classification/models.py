"""ORM/data definitions owned by this module; existing physical schema unchanged."""
import sqlalchemy as sa
from app.platform.database import Base
metadata = Base.metadata

scheme = sa.Table(
    "dim_industry_scheme",
    metadata,
    sa.Column("scheme_code", sa.String(48), primary_key=True),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("source", sa.Text, nullable=False),
    sa.Column("market_scope", sa.String(16)),
    sa.Column("taxonomy_version", sa.Text),
    sa.Column("locale", sa.String(16)),
    sa.Column("methodology", sa.Text),
    sa.Column("source_url", sa.Text),
    sa.Column("last_synced_at", sa.DateTime(timezone=True)),
    sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
)

industry = sa.Table(
    "dim_industry",
    metadata,
    sa.Column("industry_id", sa.BigInteger, primary_key=True, autoincrement=True),
    sa.Column(
        "scheme_code",
        sa.ForeignKey("dim_industry_scheme.scheme_code"),
        nullable=False,
    ),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("parent_id", sa.ForeignKey("dim_industry.industry_id")),
    sa.Column(
        "node_type",
        sa.String(16),
        nullable=False,
        server_default="category",
        comment="分类节点层级：sector 为板块，industry 为行业，category 为旧分类节点。",
    ),
    sa.Column("source_code", sa.String(128), comment="分类来源提供的稳定节点代码。"),
    sa.Column("name_en", sa.Text),
    sa.Column("description", sa.Text),
    sa.Column("display_order", sa.Integer),
    sa.Column("valid_from", sa.Date),
    sa.Column("valid_to", sa.Date),
    sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
    sa.UniqueConstraint("scheme_code", "name"),
    sa.CheckConstraint(
        "node_type IN ('sector', 'industry', 'category')",
        name="ck_dim_industry_node_type",
    ),
    sa.CheckConstraint(
        "valid_to IS NULL OR valid_from IS NULL OR valid_to > valid_from",
        name="ck_dim_industry_valid_range",
    ),
    sa.Index("ix_dim_industry_parent", "scheme_code", "parent_id"),
    sa.Index(
        "uq_dim_industry_source_code",
        "scheme_code",
        "source_code",
        unique=True,
        postgresql_where=sa.text("source_code IS NOT NULL"),
    ),
)

membership = sa.Table(
    "rel_instrument_industry",
    metadata,
    sa.Column(
        "instrument_id",
        sa.ForeignKey("dim_instrument.instrument_id"),
        primary_key=True,
    ),
    sa.Column(
        "scheme_code",
        sa.ForeignKey("dim_industry_scheme.scheme_code"),
        primary_key=True,
    ),
    sa.Column(
        "industry_id",
        sa.ForeignKey("dim_industry.industry_id"),
        nullable=False,
    ),
    sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("source_api", sa.Text, nullable=False),
    sa.Column("source_record_id", sa.Text),
    sa.Column("confidence", sa.Numeric(6, 5)),
    sa.Column("is_primary", sa.Boolean, nullable=False, server_default=sa.true()),
    sa.Column("valid_from", sa.Date),
    sa.Column("valid_to", sa.Date),
    sa.CheckConstraint(
        "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
        name="ck_rel_instrument_industry_confidence",
    ),
    sa.CheckConstraint(
        "valid_to IS NULL OR valid_from IS NULL OR valid_to > valid_from",
        name="ck_rel_instrument_industry_valid_range",
    ),
    sa.Index("ix_instrument_industry_members", "industry_id"),
)

membership_history = sa.Table(
    "hist_instrument_industry",
    metadata,
    sa.Column(
        "membership_history_id",
        sa.BigInteger,
        primary_key=True,
        autoincrement=True,
    ),
    sa.Column(
        "instrument_id",
        sa.ForeignKey("dim_instrument.instrument_id"),
        nullable=False,
    ),
    sa.Column(
        "scheme_code",
        sa.ForeignKey("dim_industry_scheme.scheme_code"),
        nullable=False,
    ),
    sa.Column(
        "industry_id",
        sa.ForeignKey("dim_industry.industry_id"),
        nullable=False,
    ),
    sa.Column("valid_from", sa.Date, nullable=False),
    sa.Column("valid_to", sa.Date),
    sa.Column(
        "observed_at",
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    ),
    sa.Column("source_api", sa.Text, nullable=False),
    sa.Column("source_record_id", sa.Text),
    sa.Column("confidence", sa.Numeric(6, 5)),
    sa.Column("is_primary", sa.Boolean, nullable=False, server_default=sa.true()),
    sa.CheckConstraint(
        "valid_to IS NULL OR valid_to > valid_from",
        name="ck_hist_instrument_industry_valid_range",
    ),
    sa.CheckConstraint(
        "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
        name="ck_hist_instrument_industry_confidence",
    ),
    sa.Index(
        "ix_hist_instrument_industry_instrument",
        "instrument_id",
        "scheme_code",
        "valid_from",
    ),
    sa.Index(
        "ix_hist_instrument_industry_node",
        "industry_id",
        "valid_from",
        "valid_to",
    ),
)

mapping = sa.Table(
    "rel_industry_mapping",
    metadata,
    sa.Column(
        "source_id",
        sa.ForeignKey("dim_industry.industry_id"),
        primary_key=True,
    ),
    sa.Column(
        "target_id",
        sa.ForeignKey("dim_industry.industry_id"),
        primary_key=True,
    ),
    sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column(
        "mapping_status",
        sa.String(16),
        nullable=False,
        server_default="approved",
    ),
    sa.Column("mapping_method", sa.Text),
    sa.Column("confidence", sa.Numeric(6, 5)),
    sa.Column("reviewed_by", sa.Text),
    sa.Column("valid_from", sa.Date),
    sa.Column("valid_to", sa.Date),
    sa.CheckConstraint(
        "mapping_status IN ('pending', 'approved', 'rejected')",
        name="ck_rel_industry_mapping_status",
    ),
    sa.CheckConstraint(
        "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
        name="ck_rel_industry_mapping_confidence",
    ),
    sa.CheckConstraint(
        "valid_to IS NULL OR valid_from IS NULL OR valid_to > valid_from",
        name="ck_rel_industry_mapping_valid_range",
    ),
)

index_member = sa.Table(
    "rel_index_constituent",
    metadata,
    sa.Column("index_symbol", sa.String(32), primary_key=True),
    sa.Column("symbol", sa.String(32), primary_key=True),
    sa.Column("snapshot_date", sa.Date, primary_key=True),
    sa.Column("source_api", sa.Text, nullable=False),
    sa.Column("effective_date", sa.Date),
    sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
)
