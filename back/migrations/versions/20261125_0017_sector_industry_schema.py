"""扩展分类节点，增加归属历史和结构化统计指标。"""

import sqlalchemy as sa
from alembic import op

from app.models.market_analysis import membership_history


revision = "20261125_0017"
down_revision = "20261124_0016"
branch_labels = None
depends_on = None


def upgrade():
    # 将分类方案来源与市场、语言、版本及方法说明拆开记录。
    scheme_columns = (
        sa.Column("market_scope", sa.String(16)),
        sa.Column("taxonomy_version", sa.Text),
        sa.Column("locale", sa.String(16)),
        sa.Column("methodology", sa.Text),
        sa.Column("source_url", sa.Text),
        sa.Column("last_synced_at", sa.DateTime(timezone=True)),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
    )
    for column in scheme_columns:
        op.add_column("dim_industry_scheme", column)

    # 为旧的平面分类补默认类型，再逐步纳入明确的板块和行业节点。
    industry_columns = (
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
    )
    for column in industry_columns:
        op.add_column("dim_industry", column)
    op.create_check_constraint(
        "ck_dim_industry_node_type",
        "dim_industry",
        "node_type IN ('sector', 'industry', 'category')",
    )
    op.create_check_constraint(
        "ck_dim_industry_valid_range",
        "dim_industry",
        "valid_to IS NULL OR valid_from IS NULL OR valid_to > valid_from",
    )
    op.create_index(
        "ix_dim_industry_parent",
        "dim_industry",
        ["scheme_code", "parent_id"],
    )
    op.create_index(
        "uq_dim_industry_source_code",
        "dim_industry",
        ["scheme_code", "source_code"],
        unique=True,
        postgresql_where=sa.text("source_code IS NOT NULL"),
    )

    # 当前归属增加来源记录、可信度和来源有效期，原有主键保持不变。
    membership_columns = (
        sa.Column("source_record_id", sa.Text),
        sa.Column("confidence", sa.Numeric(6, 5)),
        sa.Column("is_primary", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("valid_from", sa.Date),
        sa.Column("valid_to", sa.Date),
    )
    for column in membership_columns:
        op.add_column("rel_instrument_industry", column)
    op.create_check_constraint(
        "ck_rel_instrument_industry_confidence",
        "rel_instrument_industry",
        "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
    )
    op.create_check_constraint(
        "ck_rel_instrument_industry_valid_range",
        "rel_instrument_industry",
        "valid_to IS NULL OR valid_from IS NULL OR valid_to > valid_from",
    )

    # 为跨分类体系的人工映射补审核状态、映射方法和生效时间。
    mapping_columns = (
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
    )
    for column in mapping_columns:
        op.add_column("rel_industry_mapping", column)
    op.create_check_constraint(
        "ck_rel_industry_mapping_status",
        "rel_industry_mapping",
        "mapping_status IN ('pending', 'approved', 'rejected')",
    )
    op.create_check_constraint(
        "ck_rel_industry_mapping_confidence",
        "rel_industry_mapping",
        "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
    )
    op.create_check_constraint(
        "ck_rel_industry_mapping_valid_range",
        "rel_industry_mapping",
        "valid_to IS NULL OR valid_from IS NULL OR valid_to > valid_from",
    )

    # 将经常查询的行业指标变成数值列，同时保留 JSON 兼容旧查询。
    daily_columns = (
        sa.Column("currency", sa.String(8)),
        sa.Column("volume_unit", sa.String(24)),
        sa.Column("market_cap", sa.Numeric(32, 8)),
        sa.Column("dividend_yield_percent", sa.Numeric(16, 8)),
        sa.Column("change_percent", sa.Numeric(16, 8)),
        sa.Column("volume", sa.Numeric(32, 4)),
        sa.Column("turnover", sa.Numeric(32, 4)),
        sa.Column("member_count", sa.Integer),
        sa.Column("matched_stock_count", sa.Integer),
        sa.Column("industry_count", sa.Integer),
        sa.Column("performance_1w_percent", sa.Numeric(16, 8)),
        sa.Column("performance_1m_percent", sa.Numeric(16, 8)),
        sa.Column("performance_3m_percent", sa.Numeric(16, 8)),
        sa.Column("performance_6m_percent", sa.Numeric(16, 8)),
        sa.Column("performance_ytd_percent", sa.Numeric(16, 8)),
        sa.Column("performance_1y_percent", sa.Numeric(16, 8)),
        sa.Column("performance_5y_percent", sa.Numeric(16, 8)),
        sa.Column("performance_10y_percent", sa.Numeric(16, 8)),
        sa.Column("performance_all_percent", sa.Numeric(16, 8)),
        sa.Column("data_as_of", sa.DateTime(timezone=True)),
        sa.Column("source_api", sa.Text),
        sa.Column("calculation_method", sa.Text),
    )
    for column in daily_columns:
        op.add_column("fact_industry_daily", column)
    op.create_check_constraint(
        "ck_fact_industry_daily_member_count",
        "fact_industry_daily",
        "member_count IS NULL OR member_count >= 0",
    )
    op.create_check_constraint(
        "ck_fact_industry_daily_matched_count",
        "fact_industry_daily",
        "matched_stock_count IS NULL OR matched_stock_count >= 0",
    )
    op.create_check_constraint(
        "ck_fact_industry_daily_industry_count",
        "fact_industry_daily",
        "industry_count IS NULL OR industry_count >= 0",
    )

    # 历史表单独保存来源有效区间，不从采集时间推断历史归属。
    membership_history.create(op.get_bind(), checkfirst=False)


def downgrade():
    # 按依赖倒序撤销扩展结构，保留 0015 原始分类数据。
    membership_history.drop(op.get_bind(), checkfirst=True)

    op.drop_constraint(
        "ck_fact_industry_daily_industry_count",
        "fact_industry_daily",
        type_="check",
    )
    op.drop_constraint(
        "ck_fact_industry_daily_matched_count",
        "fact_industry_daily",
        type_="check",
    )
    op.drop_constraint(
        "ck_fact_industry_daily_member_count",
        "fact_industry_daily",
        type_="check",
    )
    for column in (
        "calculation_method",
        "source_api",
        "data_as_of",
        "performance_all_percent",
        "performance_10y_percent",
        "performance_5y_percent",
        "performance_1y_percent",
        "performance_ytd_percent",
        "performance_6m_percent",
        "performance_3m_percent",
        "performance_1m_percent",
        "performance_1w_percent",
        "industry_count",
        "matched_stock_count",
        "member_count",
        "turnover",
        "volume",
        "change_percent",
        "dividend_yield_percent",
        "market_cap",
        "volume_unit",
        "currency",
    ):
        op.drop_column("fact_industry_daily", column)

    op.drop_constraint(
        "ck_rel_industry_mapping_valid_range",
        "rel_industry_mapping",
        type_="check",
    )
    op.drop_constraint(
        "ck_rel_industry_mapping_confidence",
        "rel_industry_mapping",
        type_="check",
    )
    op.drop_constraint(
        "ck_rel_industry_mapping_status",
        "rel_industry_mapping",
        type_="check",
    )
    for column in (
        "valid_to",
        "valid_from",
        "reviewed_by",
        "confidence",
        "mapping_method",
        "mapping_status",
    ):
        op.drop_column("rel_industry_mapping", column)

    op.drop_constraint(
        "ck_rel_instrument_industry_valid_range",
        "rel_instrument_industry",
        type_="check",
    )
    op.drop_constraint(
        "ck_rel_instrument_industry_confidence",
        "rel_instrument_industry",
        type_="check",
    )
    for column in (
        "valid_to",
        "valid_from",
        "is_primary",
        "confidence",
        "source_record_id",
    ):
        op.drop_column("rel_instrument_industry", column)

    op.drop_index("uq_dim_industry_source_code", table_name="dim_industry")
    op.drop_index("ix_dim_industry_parent", table_name="dim_industry")
    op.drop_constraint(
        "ck_dim_industry_valid_range",
        "dim_industry",
        type_="check",
    )
    op.drop_constraint(
        "ck_dim_industry_node_type",
        "dim_industry",
        type_="check",
    )
    for column in (
        "is_active",
        "valid_to",
        "valid_from",
        "display_order",
        "description",
        "name_en",
        "source_code",
        "node_type",
    ):
        op.drop_column("dim_industry", column)

    for column in (
        "is_active",
        "last_synced_at",
        "source_url",
        "methodology",
        "locale",
        "taxonomy_version",
        "market_scope",
    ):
        op.drop_column("dim_industry_scheme", column)
