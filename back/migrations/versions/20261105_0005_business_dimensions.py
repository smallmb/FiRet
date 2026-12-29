"""新增统一证券、财务基本面和新闻模块的数据结构。"""

from alembic import op
from sqlalchemy import Boolean, String, column, table

from app.models.analytics_layers import (
    DailyValuation,
    FinancialMetricDefinition,
    FinancialMetricValue,
    FinancialReport,
    InstrumentDimension,
    NewsArticle,
    NewsInstrumentRelation,
    NewsSource,
)


revision = "20261105_0005"
down_revision = "20261105_0004"
branch_labels = None
depends_on = None


BUSINESS_TABLES = (
    InstrumentDimension,
    FinancialReport,
    FinancialMetricDefinition,
    FinancialMetricValue,
    DailyValuation,
    NewsSource,
    NewsArticle,
    NewsInstrumentRelation,
)


DEFAULT_METRICS = (
    {"metric_code": "revenue", "metric_name": "营业收入", "statement_type": "income", "default_unit": "currency", "description": "报告期内主营及其他经营业务形成的收入。", "is_derived": False},
    {"metric_code": "net_profit", "metric_name": "净利润", "statement_type": "income", "default_unit": "currency", "description": "报告期内归属于公司合并报表的净利润。", "is_derived": False},
    {"metric_code": "net_profit_parent", "metric_name": "归母净利润", "statement_type": "income", "default_unit": "currency", "description": "报告期内归属于母公司股东的净利润。", "is_derived": False},
    {"metric_code": "total_assets", "metric_name": "总资产", "statement_type": "balance", "default_unit": "currency", "description": "报告期末资产负债表资产总计。", "is_derived": False},
    {"metric_code": "total_liabilities", "metric_name": "总负债", "statement_type": "balance", "default_unit": "currency", "description": "报告期末资产负债表负债合计。", "is_derived": False},
    {"metric_code": "operating_cash_flow", "metric_name": "经营活动现金流量净额", "statement_type": "cashflow", "default_unit": "currency", "description": "报告期经营活动产生的现金流量净额。", "is_derived": False},
    {"metric_code": "eps_basic", "metric_name": "基本每股收益", "statement_type": "income", "default_unit": "currency_per_share", "description": "报告期基本每股收益，币种以来源披露为准。", "is_derived": False},
    {"metric_code": "eps_diluted", "metric_name": "稀释每股收益", "statement_type": "income", "default_unit": "currency_per_share", "description": "考虑潜在普通股影响后的每股收益。", "is_derived": False},
    {"metric_code": "roe", "metric_name": "净资产收益率", "statement_type": "ratio", "default_unit": "percent", "description": "净利润与平均股东权益的比率，记录为百分数值。", "is_derived": False},
)


def _create_business_tables() -> None:
    """按外键依赖顺序创建本次新增的数据表。"""
    bind = op.get_bind()
    for model in BUSINESS_TABLES:
        model.__table__.create(bind=bind, checkfirst=True)


def _seed_instruments() -> None:
    """从现有四类证券维度表复制统一标识，不改写行情记录。"""
    op.execute(
        """
        INSERT INTO dim_instrument
            (symbol, instrument_type, market, name, currency, is_active, source, fetched_at)
        SELECT source_rows.symbol, source_rows.instrument_type, source_rows.market,
               source_rows.name, source_rows.currency, source_rows.is_active,
               source_rows.source, source_rows.fetched_at
        FROM (
            SELECT symbol, 'stock' AS instrument_type, 'CN' AS market, name, currency,
                   is_active, source, fetched_at FROM dim_a_stock
            UNION ALL
            SELECT symbol, 'stock', 'HK', name, currency, is_active, source, fetched_at FROM dim_hk_stock
            UNION ALL
            SELECT symbol, 'index', 'CN', name, currency, TRUE, source, fetched_at FROM dim_mainland_index
            UNION ALL
            SELECT symbol, 'index', 'HK', name, currency, TRUE, source, fetched_at FROM dim_hk_index
        ) AS source_rows
        ON CONFLICT (instrument_type, symbol) DO UPDATE SET
            market = EXCLUDED.market,
            name = EXCLUDED.name,
            currency = EXCLUDED.currency,
            is_active = EXCLUDED.is_active,
            source = EXCLUDED.source,
            fetched_at = EXCLUDED.fetched_at
        """
    )


def _seed_metric_dictionary() -> None:
    """插入基础财务指标定义，后续采集按统一代码写入数值。"""
    metric_table = table(
        "dim_financial_metric",
        column("metric_code", String),
        column("metric_name", String),
        column("statement_type", String),
        column("default_unit", String),
        column("description", String),
        column("is_derived", Boolean),
    )
    op.bulk_insert(metric_table, list(DEFAULT_METRICS))


def upgrade() -> None:
    """创建第一批财务与新闻表，并为已有标的补齐统一证券维度。"""
    _create_business_tables()
    _seed_instruments()
    _seed_metric_dictionary()


def downgrade() -> None:
    """按依赖反向顺序删除本次新增表。"""
    bind = op.get_bind()
    for model in reversed(BUSINESS_TABLES):
        model.__table__.drop(bind=bind, checkfirst=True)
