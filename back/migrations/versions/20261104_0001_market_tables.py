"""创建证券、行情、日 K 与同步记录表。"""

from alembic import op

from app.models.market import (
    MarketIndex,
    MarketIndexDailyBar,
    MarketIndexQuote,
    Security,
    StockDailyBar,
    StockQuote,
    SyncLog,
)

revision = "20261104_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """按此版本的表清单创建 PostgreSQL 基础行情表。"""
    tables = (
        Security.__table__,
        StockQuote.__table__,
        StockDailyBar.__table__,
        MarketIndex.__table__,
        MarketIndexQuote.__table__,
        MarketIndexDailyBar.__table__,
        SyncLog.__table__,
    )
    for table in tables:
        table.create(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    """回退当前迁移创建的数据库表。"""
    for table in reversed((
        Security.__table__,
        StockQuote.__table__,
        StockDailyBar.__table__,
        MarketIndex.__table__,
        MarketIndexQuote.__table__,
        MarketIndexDailyBar.__table__,
        SyncLog.__table__,
    )):
        table.drop(bind=op.get_bind(), checkfirst=True)
