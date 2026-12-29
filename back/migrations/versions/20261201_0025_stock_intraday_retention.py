"""增加股票分钟行情按交易日清理所需的索引。"""

from alembic import op


revision = "20261201_0025"
down_revision = "20261125_0024"
branch_labels = None
depends_on = None


def upgrade():
    """增加按交易日期定位过期股票分钟记录的索引。"""
    op.execute("SET LOCAL lock_timeout='5s'")
    op.create_index(
        "ix_fact_a_stock_intraday_trade_date",
        "fact_a_stock_intraday_bar",
        ["trade_date"],
    )
    op.create_index(
        "ix_fact_hk_stock_intraday_trade_date",
        "fact_hk_stock_intraday_bar",
        ["trade_date"],
    )


def downgrade():
    """回滚按交易日清理使用的索引。"""
    op.drop_index("ix_fact_hk_stock_intraday_trade_date", table_name="fact_hk_stock_intraday_bar")
    op.drop_index("ix_fact_a_stock_intraday_trade_date", table_name="fact_a_stock_intraday_bar")
