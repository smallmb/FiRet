"""ORM/data definitions owned by this module; existing physical schema unchanged."""
import sqlalchemy as sa
from app.platform.database import Base
metadata = Base.metadata

daily = sa.Table(
    "fact_industry_daily",
    metadata,
    sa.Column(
        "industry_id",
        sa.ForeignKey("dim_industry.industry_id"),
        primary_key=True,
    ),
    sa.Column("trade_date", sa.Date, primary_key=True),
    sa.Column(
        "session_code",
        sa.String(8),
        primary_key=True,
        nullable=False,
        server_default="PM",
        comment="统计快照所属交易时段：AM 为午盘，PM 为收盘。",
    ),
    sa.Column("payload", sa.JSON, nullable=False),
    sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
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
    sa.CheckConstraint(
        "member_count IS NULL OR member_count >= 0",
        name="ck_fact_industry_daily_member_count",
    ),
    sa.CheckConstraint(
        "matched_stock_count IS NULL OR matched_stock_count >= 0",
        name="ck_fact_industry_daily_matched_count",
    ),
    sa.CheckConstraint(
        "industry_count IS NULL OR industry_count >= 0",
        name="ck_fact_industry_daily_industry_count",
    ),
)

index_breadth = sa.Table(
    "fact_index_breadth_daily",
    metadata,
    sa.Column("index_symbol", sa.String(32), primary_key=True),
    sa.Column("trade_date", sa.Date, primary_key=True),
    sa.Column("payload", sa.JSON, nullable=False),
    sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
)
