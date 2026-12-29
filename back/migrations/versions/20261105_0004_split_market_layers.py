"""按资产类别拆分维度表和行情事实表，并迁移已有行情。"""

from alembic import op

from app.models.market import (
    IntradayBar,
    MarketIndex,
    MarketIndexDailyBar,
    MarketIndexQuote,
    Security,
    StockDailyBar,
    StockQuote,
)
from app.models.market_layers import (
    AStockDailyBar,
    AStockDimension,
    AStockIntradayBar,
    AStockQuote,
    HKIndexDailyBar,
    HKIndexDimension,
    HKIndexIntradayBar,
    HKIndexQuote,
    HKStockDailyBar,
    HKStockDimension,
    HKStockIntradayBar,
    HKStockQuote,
    MainlandIndexDailyBar,
    MainlandIndexDimension,
    MainlandIndexIntradayBar,
    MainlandIndexQuote,
)

revision = "20261105_0004"
down_revision = "20261105_0003"
branch_labels = None
depends_on = None


NEW_TABLES = (
    AStockDimension,
    HKStockDimension,
    MainlandIndexDimension,
    HKIndexDimension,
    AStockQuote,
    HKStockQuote,
    MainlandIndexQuote,
    HKIndexQuote,
    AStockDailyBar,
    HKStockDailyBar,
    MainlandIndexDailyBar,
    HKIndexDailyBar,
    AStockIntradayBar,
    HKStockIntradayBar,
    MainlandIndexIntradayBar,
    HKIndexIntradayBar,
)

OLD_TABLES = (
    Security,
    StockQuote,
    StockDailyBar,
    MarketIndex,
    MarketIndexQuote,
    MarketIndexDailyBar,
    IntradayBar,
)


def _create_tables(models: tuple[type, ...]) -> None:
    """按依赖顺序创建一组 ORM 表。"""
    bind = op.get_bind()
    for model in models:
        model.__table__.create(bind=bind, checkfirst=True)


def _copy_old_rows_to_layers() -> None:
    """将旧混合表按 A 股、港股和指数市场迁移到新分层。"""
    connection = op.get_bind()
    statements = (
        """
        INSERT INTO dim_a_stock
            (symbol, code, market, name, exchange, currency, sector, industry, is_active, source, fetched_at)
        SELECT symbol, code, market, name, exchange, currency, sector, industry, is_active, source, fetched_at
        FROM security WHERE market IN ('SSE', 'SZSE', 'BSE')
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO dim_hk_stock
            (symbol, code, market, name, exchange, currency, sector, industry, is_active, source, fetched_at)
        SELECT symbol, code, market, name, exchange, currency, sector, industry, is_active, source, fetched_at
        FROM security WHERE market = 'HKEX'
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO dim_mainland_index
            (symbol, code, market, name, category, currency, source, fetched_at)
        SELECT symbol, code, market, name, NULL, currency, source, fetched_at
        FROM market_index WHERE market <> 'HKEX'
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO dim_hk_index
            (symbol, code, market, name, category, currency, source, fetched_at)
        SELECT symbol, code, market, name, NULL, currency, source, fetched_at
        FROM market_index WHERE market = 'HKEX'
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO dim_a_stock
            (symbol, code, market, name, exchange, currency, is_active, source, fetched_at)
        SELECT DISTINCT i.symbol, split_part(i.symbol, ':', 2), split_part(i.symbol, ':', 1),
            split_part(i.symbol, ':', 2),
            CASE split_part(i.symbol, ':', 1)
                WHEN 'SSE' THEN '上海证券交易所'
                WHEN 'SZSE' THEN '深圳证券交易所'
                ELSE '北京证券交易所'
            END,
            'CNY', TRUE, '迁移自旧分时行情', CURRENT_TIMESTAMP
        FROM intraday_bar AS i
        WHERE i.instrument_kind = 'stock'
          AND split_part(i.symbol, ':', 1) IN ('SSE', 'SZSE', 'BSE')
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO dim_hk_stock
            (symbol, code, market, name, exchange, currency, is_active, source, fetched_at)
        SELECT DISTINCT i.symbol, split_part(i.symbol, ':', 2), 'HKEX',
            split_part(i.symbol, ':', 2), '香港交易所', 'HKD', TRUE,
            '迁移自旧分时行情', CURRENT_TIMESTAMP
        FROM intraday_bar AS i
        WHERE i.instrument_kind = 'stock' AND left(i.symbol, 5) = 'HKEX:'
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO dim_mainland_index
            (symbol, code, market, name, currency, source, fetched_at)
        SELECT DISTINCT i.symbol, split_part(i.symbol, ':', 2), split_part(i.symbol, ':', 1),
            split_part(i.symbol, ':', 2), 'CNY', '迁移自旧分时行情', CURRENT_TIMESTAMP
        FROM intraday_bar AS i
        WHERE i.instrument_kind = 'index'
          AND split_part(i.symbol, ':', 1) IN ('SSE', 'SZSE', 'BSE', 'CSI')
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO dim_hk_index
            (symbol, code, market, name, currency, source, fetched_at)
        SELECT DISTINCT i.symbol, split_part(i.symbol, ':', 2), 'HKEX',
            split_part(i.symbol, ':', 2), 'HKD', '迁移自旧分时行情', CURRENT_TIMESTAMP
        FROM intraday_bar AS i
        WHERE i.instrument_kind = 'index' AND left(i.symbol, 5) = 'HKEX:'
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO fact_a_stock_quote
            (symbol, as_of, price, change, change_percent, open, high, low, previous_close,
             volume, volume_unit, turnover, provider, source_api, fetched_at)
        SELECT q.symbol, q.as_of, q.price, q.change, q.change_percent, q.open, q.high, q.low,
            q.previous_close, q.volume, q.volume_unit, q.turnover, q.provider, q.source_api, q.fetched_at
        FROM stock_quote AS q JOIN dim_a_stock AS d ON d.symbol = q.symbol WHERE TRUE
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO fact_hk_stock_quote
            (symbol, as_of, price, change, change_percent, open, high, low, previous_close,
             volume, volume_unit, turnover, provider, source_api, fetched_at)
        SELECT q.symbol, q.as_of, q.price, q.change, q.change_percent, q.open, q.high, q.low,
            q.previous_close, q.volume, q.volume_unit, q.turnover, q.provider, q.source_api, q.fetched_at
        FROM stock_quote AS q JOIN dim_hk_stock AS d ON d.symbol = q.symbol WHERE TRUE
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO fact_mainland_index_quote
            (symbol, as_of, price, change, change_percent, volume, turnover, provider, source_api, fetched_at)
        SELECT q.symbol, q.as_of, q.price, q.change, q.change_percent, q.volume, q.turnover,
            q.provider, q.source_api, q.fetched_at
        FROM market_index_quote AS q JOIN dim_mainland_index AS d ON d.symbol = q.symbol WHERE TRUE
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO fact_hk_index_quote
            (symbol, as_of, price, change, change_percent, volume, turnover, provider, source_api, fetched_at)
        SELECT q.symbol, q.as_of, q.price, q.change, q.change_percent, q.volume, q.turnover,
            q.provider, q.source_api, q.fetched_at
        FROM market_index_quote AS q JOIN dim_hk_index AS d ON d.symbol = q.symbol WHERE TRUE
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO fact_a_stock_daily_bar
            (symbol, trade_date, adjust_mode, open, high, low, close, volume, turnover,
             currency, volume_unit, provider, source_api, fetched_at)
        SELECT b.symbol, b.trade_date, b.adjust_mode, b.open, b.high, b.low, b.close, b.volume,
            b.turnover, b.currency, b.volume_unit, b.provider, b.source_api, b.fetched_at
        FROM stock_daily_bar AS b JOIN dim_a_stock AS d ON d.symbol = b.symbol WHERE TRUE
        ON CONFLICT (symbol, trade_date, adjust_mode) DO NOTHING
        """,
        """
        INSERT INTO fact_hk_stock_daily_bar
            (symbol, trade_date, adjust_mode, open, high, low, close, volume, turnover,
             currency, volume_unit, provider, source_api, fetched_at)
        SELECT b.symbol, b.trade_date, b.adjust_mode, b.open, b.high, b.low, b.close, b.volume,
            b.turnover, b.currency, b.volume_unit, b.provider, b.source_api, b.fetched_at
        FROM stock_daily_bar AS b JOIN dim_hk_stock AS d ON d.symbol = b.symbol WHERE TRUE
        ON CONFLICT (symbol, trade_date, adjust_mode) DO NOTHING
        """,
        """
        INSERT INTO fact_mainland_index_daily_bar
            (symbol, trade_date, open, high, low, close, volume, turnover, currency, provider, source_api, fetched_at)
        SELECT b.symbol, b.trade_date, b.open, b.high, b.low, b.close, b.volume, b.turnover,
            b.currency, b.provider, b.source_api, b.fetched_at
        FROM market_index_daily_bar AS b JOIN dim_mainland_index AS d ON d.symbol = b.symbol WHERE TRUE
        ON CONFLICT (symbol, trade_date) DO NOTHING
        """,
        """
        INSERT INTO fact_hk_index_daily_bar
            (symbol, trade_date, open, high, low, close, volume, turnover, currency, provider, source_api, fetched_at)
        SELECT b.symbol, b.trade_date, b.open, b.high, b.low, b.close, b.volume, b.turnover,
            b.currency, b.provider, b.source_api, b.fetched_at
        FROM market_index_daily_bar AS b JOIN dim_hk_index AS d ON d.symbol = b.symbol WHERE TRUE
        ON CONFLICT (symbol, trade_date) DO NOTHING
        """,
        """
        INSERT INTO fact_a_stock_intraday_bar
            (symbol, trade_date, bar_time, open, high, low, close, volume, turnover, average,
             currency, volume_unit, provider, source_api, fetched_at)
        SELECT i.symbol, i.trade_date, i.bar_time, i.open, i.high, i.low, i.close, i.volume,
            i.turnover, i.average, i.currency, i.volume_unit, i.provider, i.source_api, i.fetched_at
        FROM intraday_bar AS i JOIN dim_a_stock AS d ON d.symbol = i.symbol
        WHERE i.instrument_kind = 'stock' AND d.market <> 'HKEX'
        ON CONFLICT (symbol, bar_time) DO NOTHING
        """,
        """
        INSERT INTO fact_hk_stock_intraday_bar
            (symbol, trade_date, bar_time, open, high, low, close, volume, turnover, average,
             currency, volume_unit, provider, source_api, fetched_at)
        SELECT i.symbol, i.trade_date, i.bar_time, i.open, i.high, i.low, i.close, i.volume,
            i.turnover, i.average, i.currency, i.volume_unit, i.provider, i.source_api, i.fetched_at
        FROM intraday_bar AS i JOIN dim_hk_stock AS d ON d.symbol = i.symbol
        WHERE i.instrument_kind = 'stock'
        ON CONFLICT (symbol, bar_time) DO NOTHING
        """,
        """
        INSERT INTO fact_mainland_index_intraday_bar
            (symbol, trade_date, bar_time, open, high, low, close, volume, turnover, average,
             currency, volume_unit, provider, source_api, fetched_at)
        SELECT i.symbol, i.trade_date, i.bar_time, i.open, i.high, i.low, i.close, i.volume,
            i.turnover, i.average, i.currency, i.volume_unit, i.provider, i.source_api, i.fetched_at
        FROM intraday_bar AS i JOIN dim_mainland_index AS d ON d.symbol = i.symbol
        WHERE i.instrument_kind = 'index'
        ON CONFLICT (symbol, bar_time) DO NOTHING
        """,
        """
        INSERT INTO fact_hk_index_intraday_bar
            (symbol, trade_date, bar_time, open, high, low, close, volume, turnover, average,
             currency, volume_unit, provider, source_api, fetched_at)
        SELECT i.symbol, i.trade_date, i.bar_time, i.open, i.high, i.low, i.close, i.volume,
            i.turnover, i.average, i.currency, i.volume_unit, i.provider, i.source_api, i.fetched_at
        FROM intraday_bar AS i JOIN dim_hk_index AS d ON d.symbol = i.symbol
        WHERE i.instrument_kind = 'index'
        ON CONFLICT (symbol, bar_time) DO NOTHING
        """,
    )
    for statement in statements:
        connection.exec_driver_sql(statement)


def _drop_old_tables() -> None:
    """删除已迁移的混合行情表，避免旧表继续成为第二数据源。"""
    bind = op.get_bind()
    for model in reversed(OLD_TABLES):
        model.__table__.drop(bind=bind, checkfirst=True)


def _copy_layers_to_old_rows() -> None:
    """回退迁移时把新分层中的最新数据合并回旧表结构。"""
    connection = op.get_bind()
    statements = (
        """
        INSERT INTO security
            (symbol, code, market, name, exchange, currency, sector, industry, is_active, source, fetched_at)
        SELECT symbol, code, market, name, exchange, currency, sector, industry, is_active, source, fetched_at FROM dim_a_stock WHERE TRUE
        UNION ALL
        SELECT symbol, code, market, name, exchange, currency, sector, industry, is_active, source, fetched_at FROM dim_hk_stock WHERE TRUE
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO market_index (symbol, code, market, name, currency, source, fetched_at)
        SELECT symbol, code, market, name, currency, source, fetched_at FROM dim_mainland_index WHERE TRUE
        UNION ALL
        SELECT symbol, code, market, name, currency, source, fetched_at FROM dim_hk_index WHERE TRUE
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO stock_quote
            (symbol, as_of, price, change, change_percent, open, high, low, previous_close,
             volume, volume_unit, turnover, provider, source_api, fetched_at)
        SELECT symbol, as_of, price, change, change_percent, open, high, low, previous_close,
            volume, volume_unit, turnover, provider, source_api, fetched_at FROM fact_a_stock_quote WHERE TRUE
        UNION ALL
        SELECT symbol, as_of, price, change, change_percent, open, high, low, previous_close,
            volume, volume_unit, turnover, provider, source_api, fetched_at FROM fact_hk_stock_quote WHERE TRUE
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO market_index_quote
            (symbol, as_of, price, change, change_percent, volume, turnover, provider, source_api, fetched_at)
        SELECT symbol, as_of, price, change, change_percent, volume, turnover, provider, source_api, fetched_at FROM fact_mainland_index_quote WHERE TRUE
        UNION ALL
        SELECT symbol, as_of, price, change, change_percent, volume, turnover, provider, source_api, fetched_at FROM fact_hk_index_quote WHERE TRUE
        ON CONFLICT (symbol) DO NOTHING
        """,
        """
        INSERT INTO stock_daily_bar
            (symbol, trade_date, adjust_mode, open, high, low, close, volume, turnover,
             currency, volume_unit, provider, source_api, fetched_at)
        SELECT symbol, trade_date, adjust_mode, open, high, low, close, volume, turnover,
            currency, volume_unit, provider, source_api, fetched_at FROM fact_a_stock_daily_bar WHERE TRUE
        UNION ALL
        SELECT symbol, trade_date, adjust_mode, open, high, low, close, volume, turnover,
            currency, volume_unit, provider, source_api, fetched_at FROM fact_hk_stock_daily_bar WHERE TRUE
        ON CONFLICT (symbol, trade_date, adjust_mode) DO NOTHING
        """,
        """
        INSERT INTO market_index_daily_bar
            (symbol, trade_date, open, high, low, close, volume, turnover, currency, provider, source_api, fetched_at)
        SELECT symbol, trade_date, open, high, low, close, volume, turnover, currency, provider, source_api, fetched_at FROM fact_mainland_index_daily_bar WHERE TRUE
        UNION ALL
        SELECT symbol, trade_date, open, high, low, close, volume, turnover, currency, provider, source_api, fetched_at FROM fact_hk_index_daily_bar WHERE TRUE
        ON CONFLICT (symbol, trade_date) DO NOTHING
        """,
        """
        INSERT INTO intraday_bar
            (instrument_kind, symbol, trade_date, bar_time, open, high, low, close, volume, turnover,
             average, currency, volume_unit, provider, source_api, fetched_at)
        SELECT 'stock', symbol, trade_date, bar_time, open, high, low, close, volume, turnover,
            average, currency, volume_unit, provider, source_api, fetched_at FROM fact_a_stock_intraday_bar WHERE TRUE
        UNION ALL
        SELECT 'stock', symbol, trade_date, bar_time, open, high, low, close, volume, turnover,
            average, currency, volume_unit, provider, source_api, fetched_at FROM fact_hk_stock_intraday_bar WHERE TRUE
        UNION ALL
        SELECT 'index', symbol, trade_date, bar_time, open, high, low, close, volume, turnover,
            average, currency, volume_unit, provider, source_api, fetched_at FROM fact_mainland_index_intraday_bar WHERE TRUE
        UNION ALL
        SELECT 'index', symbol, trade_date, bar_time, open, high, low, close, volume, turnover,
            average, currency, volume_unit, provider, source_api, fetched_at FROM fact_hk_index_intraday_bar WHERE TRUE
        ON CONFLICT (instrument_kind, symbol, bar_time) DO NOTHING
        """,
    )
    for statement in statements:
        connection.exec_driver_sql(statement)


def upgrade() -> None:
    """创建四类维度与事实表，迁移数据后退役旧混合表。"""
    _create_tables(NEW_TABLES)
    _copy_old_rows_to_layers()
    _drop_old_tables()


def downgrade() -> None:
    """重建旧表、回填新结构数据，并删除本迁移创建的分层表。"""
    _create_tables(OLD_TABLES)
    _copy_layers_to_old_rows()
    bind = op.get_bind()
    for model in reversed(NEW_TABLES):
        model.__table__.drop(bind=bind, checkfirst=True)
