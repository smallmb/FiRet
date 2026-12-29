"""为当前 PostgreSQL 表和字段添加简体中文说明。"""

from alembic import op


revision = "20261105_0003"
down_revision = "20261105_0002"
branch_labels = None
depends_on = None


# 集中维护数据表及字段的中文说明，供 DataGrip 等数据库客户端读取。
TABLE_COMMENTS = {
    "alembic_version": (
        "Alembic 数据库迁移版本记录，由迁移工具自动维护。",
        {
            "version_num": "当前已应用的数据库结构迁移版本号。",
        },
    ),
    "security": (
        "中国大陆及中国香港的证券基础资料。",
        {
            "symbol": "系统内证券唯一标识，供行情数据和接口关联使用。",
            "code": "证券在所属市场使用的代码。",
            "market": "证券所属市场代码，例如 SSE、SZSE 或 HKEX。",
            "name": "证券名称。",
            "exchange": "证券上市或交易的交易所名称。",
            "currency": "证券报价使用的币种代码，例如 CNY 或 HKD。",
            "sector": "证券所属板块；数据源未提供时为空。",
            "industry": "证券所属行业；数据源未提供时为空。",
            "is_active": "本系统维护的证券是否处于有效状态。",
            "source": "证券基础资料的数据来源。",
            "fetched_at": "最近一次成功获取证券基础资料的时间。",
        },
    ),
    "stock_quote": (
        "股票最近一次成功采集的行情报价快照。",
        {
            "symbol": "对应证券的系统内唯一标识。",
            "as_of": "数据源提供的行情时间文本；可能为空。",
            "price": "最新成交价或数据源提供的当前价格。",
            "change": "相对前收盘价的价格变动值。",
            "change_percent": "相对前收盘价的涨跌幅百分比数值。",
            "open": "当日开盘价；数据源未提供时为空。",
            "high": "当日最高价；数据源未提供时为空。",
            "low": "当日最低价；数据源未提供时为空。",
            "previous_close": "前一交易日收盘价；数据源未提供时为空。",
            "volume": "数据源提供的当日成交量数值。",
            "volume_unit": "成交量单位，例如股或手。",
            "turnover": "数据源提供的当日成交额数值。",
            "provider": "行情数据提供方名称。",
            "source_api": "本条行情所使用的数据接口或数据文件标识。",
            "fetched_at": "本系统采集该行情快照的时间。",
        },
    ),
    "stock_daily_bar": (
        "按证券、交易日期和复权方式保存的股票日 K 线。",
        {
            "id": "日 K 线记录的数据库自增主键。",
            "symbol": "对应证券的系统内唯一标识。",
            "trade_date": "该根日 K 线对应的交易日期。",
            "adjust_mode": "价格复权方式，例如不复权、前复权或后复权。",
            "open": "当日开盘价。",
            "high": "当日最高价。",
            "low": "当日最低价。",
            "close": "当日收盘价。",
            "volume": "该交易日的数据源成交量数值。",
            "turnover": "该交易日的数据源成交额数值。",
            "currency": "价格和成交额使用的币种代码。",
            "volume_unit": "成交量单位，例如股或手。",
            "provider": "日 K 线数据提供方名称。",
            "source_api": "本条日 K 线所使用的数据接口或数据文件标识。",
            "fetched_at": "本系统采集或更新该条日 K 线的时间。",
        },
    ),
    "market_index": (
        "中国大陆及中国香港市场指数的基础资料。",
        {
            "symbol": "系统内指数唯一标识，供指数行情关联使用。",
            "code": "指数在所属市场使用的代码。",
            "market": "指数所属市场代码，例如 SSE、SZSE 或 HKEX。",
            "name": "指数名称。",
            "currency": "指数行情使用的币种或显示单位代码。",
            "source": "指数基础资料的数据来源。",
            "fetched_at": "最近一次成功获取指数基础资料的时间。",
        },
    ),
    "market_index_quote": (
        "指数最近一次成功采集的行情报价快照。",
        {
            "symbol": "对应指数的系统内唯一标识。",
            "as_of": "数据源提供的指数行情时间文本；可能为空。",
            "price": "数据源提供的指数最新点位。",
            "change": "指数相对前收盘点位的变动值。",
            "change_percent": "指数相对前收盘点位的涨跌幅百分比数值。",
            "volume": "数据源提供的指数成交量数值。",
            "turnover": "数据源提供的指数成交额数值。",
            "provider": "指数行情数据提供方名称。",
            "source_api": "本条指数行情所使用的数据接口或数据文件标识。",
            "fetched_at": "本系统采集该指数行情快照的时间。",
        },
    ),
    "market_index_daily_bar": (
        "按交易日期保存的大陆及香港市场指数日 K 线。",
        {
            "id": "指数日 K 线记录的数据库自增主键。",
            "symbol": "对应指数的系统内唯一标识。",
            "trade_date": "该根指数日 K 线对应的交易日期。",
            "open": "指数当日开盘点位。",
            "high": "指数当日最高点位。",
            "low": "指数当日最低点位。",
            "close": "指数当日收盘点位。",
            "volume": "该交易日的数据源成交量数值。",
            "turnover": "该交易日的数据源成交额数值。",
            "currency": "数据源为该指数行情提供的币种或显示单位代码。",
            "provider": "指数日 K 线数据提供方名称。",
            "source_api": "本条指数日 K 线所使用的数据接口或数据文件标识。",
            "fetched_at": "本系统采集或更新该条指数日 K 线的时间。",
        },
    ),
    "sync_log": (
        "行情同步任务的执行状态、时间和处理记录。",
        {
            "id": "同步任务记录的数据库自增主键。",
            "category": "同步任务类别，例如股票、指数或分时行情。",
            "status": "同步任务执行状态，例如运行中、成功或失败。",
            "started_at": "同步任务开始执行的时间。",
            "completed_at": "同步任务结束的时间；仍在执行时为空。",
            "row_count": "本次任务成功处理或写入的数据行数。",
            "message": "任务结果摘要或错误信息；没有补充信息时为空。",
        },
    ),
    "intraday_bar": (
        "按证券或指数及分钟时间保存的分时行情数据。",
        {
            "id": "分钟行情记录的数据库自增主键。",
            "instrument_kind": "行情标的类型，例如股票或指数。",
            "symbol": "行情标的的系统内代码。",
            "trade_date": "该条分钟行情对应的交易日期。",
            "bar_time": "分钟行情时间戳，按带时区时间保存。",
            "open": "该分钟开盘价或开盘点位；数据源未提供时为空。",
            "high": "该分钟最高价或最高点位。",
            "low": "该分钟最低价或最低点位。",
            "close": "该分钟收盘价或收盘点位。",
            "volume": "该分钟的数据源成交量数值。",
            "turnover": "该分钟的数据源成交额数值。",
            "average": "数据源提供的该分钟均价；未提供时为空。",
            "currency": "价格、点位或成交额对应的币种代码。",
            "volume_unit": "成交量单位，例如股或手。",
            "provider": "分钟行情数据提供方名称。",
            "source_api": "本条分钟行情所使用的数据接口或数据文件标识。",
            "fetched_at": "本系统采集或更新该条分钟行情的时间。",
        },
    ),
}


def _comment_sql_literal(value: str) -> str:
    """转义迁移内固定中文说明中的 SQL 单引号。"""
    return "'" + value.replace("'", "''") + "'"


def _apply_comments(clear: bool = False) -> None:
    """使用 PostgreSQL COMMENT 命令设置或清除表和字段说明。"""
    connection = op.get_bind()
    preparer = connection.dialect.identifier_preparer
    schema = preparer.quote_schema("public")
    comment_value = "NULL" if clear else None

    for table, (table_comment, columns) in TABLE_COMMENTS.items():
        quoted_table = f"{schema}.{preparer.quote(table)}"
        table_value = comment_value or _comment_sql_literal(table_comment)
        connection.exec_driver_sql(f"COMMENT ON TABLE {quoted_table} IS {table_value}")

        for column, column_comment in columns.items():
            quoted_column = preparer.quote(column)
            column_value = comment_value or _comment_sql_literal(column_comment)
            connection.exec_driver_sql(
                f"COMMENT ON COLUMN {quoted_table}.{quoted_column} IS {column_value}"
            )


def upgrade() -> None:
    """为 public 模式内的全部项目表及字段写入中文说明。"""
    _apply_comments()


def downgrade() -> None:
    """清除本迁移添加的表和字段说明。"""
    _apply_comments(clear=True)
