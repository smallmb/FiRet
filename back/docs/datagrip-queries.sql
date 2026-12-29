-- 核对当前连接，避免误查其他项目的数据库。
SELECT current_database() AS database_name, current_user AS user_name, current_schema() AS schema_name;

-- 对比四类资产的维度记录、最新报价、日线和分钟数据数量。
SELECT 'A股股票' AS asset_market,
       (SELECT count(*) FROM public.dim_a_stock) AS dimension_count,
       (SELECT count(*) FROM public.fact_a_stock_quote) AS quote_count,
       (SELECT count(*) FROM public.fact_a_stock_daily_bar) AS daily_count,
       (SELECT count(*) FROM public.fact_a_stock_intraday_bar) AS intraday_count
UNION ALL
SELECT '港股股票',
       (SELECT count(*) FROM public.dim_hk_stock),
       (SELECT count(*) FROM public.fact_hk_stock_quote),
       (SELECT count(*) FROM public.fact_hk_stock_daily_bar),
       (SELECT count(*) FROM public.fact_hk_stock_intraday_bar)
UNION ALL
SELECT '大陆指数',
       (SELECT count(*) FROM public.dim_mainland_index),
       (SELECT count(*) FROM public.fact_mainland_index_quote),
       (SELECT count(*) FROM public.fact_mainland_index_daily_bar),
       (SELECT count(*) FROM public.fact_mainland_index_intraday_bar)
UNION ALL
SELECT '香港指数',
       (SELECT count(*) FROM public.dim_hk_index),
       (SELECT count(*) FROM public.fact_hk_index_quote),
       (SELECT count(*) FROM public.fact_hk_index_daily_bar),
       (SELECT count(*) FROM public.fact_hk_index_intraday_bar);

-- 查看所有业务表和字段的数据类型、空值约束及 PostgreSQL 中文字段注释。
SELECT table_name, ordinal_position, column_name, data_type, is_nullable, col_description(format('%I.%I', table_schema, table_name)::regclass, ordinal_position) AS column_comment
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;

-- 查询中证 A50 维度及报价；没有现货时维度仍存在，报价列为空。
SELECT d.symbol, d.name AS source_name, d.display_name, d.category,
       q.price, q.change_percent, q.provider, q.as_of, q.fetched_at
FROM public.dim_mainland_index AS d
LEFT JOIN public.fact_mainland_index_quote AS q USING (symbol)
WHERE d.symbol = 'CSI:930050';

-- 查看四类资产最近采集的分钟覆盖与来源。
SELECT 'A股股票' AS asset_market, symbol, trade_date, provider, source_api,
       count(*) AS minute_count,
       min(bar_time AT TIME ZONE 'Asia/Shanghai') AS first_minute,
       max(bar_time AT TIME ZONE 'Asia/Shanghai') AS last_minute
FROM public.fact_a_stock_intraday_bar
GROUP BY symbol, trade_date, provider, source_api
UNION ALL
SELECT '港股股票', symbol, trade_date, provider, source_api, count(*),
       min(bar_time AT TIME ZONE 'Asia/Shanghai'), max(bar_time AT TIME ZONE 'Asia/Shanghai')
FROM public.fact_hk_stock_intraday_bar
GROUP BY symbol, trade_date, provider, source_api
UNION ALL
SELECT '大陆指数', symbol, trade_date, provider, source_api, count(*),
       min(bar_time AT TIME ZONE 'Asia/Shanghai'), max(bar_time AT TIME ZONE 'Asia/Shanghai')
FROM public.fact_mainland_index_intraday_bar
GROUP BY symbol, trade_date, provider, source_api
UNION ALL
SELECT '香港指数', symbol, trade_date, provider, source_api, count(*),
       min(bar_time AT TIME ZONE 'Asia/Shanghai'), max(bar_time AT TIME ZONE 'Asia/Shanghai')
FROM public.fact_hk_index_intraday_bar
GROUP BY symbol, trade_date, provider, source_api
ORDER BY trade_date DESC, asset_market, symbol;

-- 查看上证指数最近交易日一分钟 OHLC，并转换为上海时间。
SELECT bar_time AT TIME ZONE 'Asia/Shanghai' AS local_time,
       open, high, low, close, volume, volume_unit, turnover, provider, source_api, fetched_at
FROM public.fact_mainland_index_intraday_bar
WHERE symbol = 'SSE:000001'
  AND trade_date = (
      SELECT max(trade_date)
      FROM public.fact_mainland_index_intraday_bar
      WHERE symbol = 'SSE:000001'
  )
ORDER BY bar_time;

-- 查询 A 股日线；不同复权口径不可混合。
SELECT symbol, trade_date, adjust_mode, open, high, low, close, volume, provider
FROM public.fact_a_stock_daily_bar
WHERE symbol = 'SSE:600036' AND adjust_mode = 'none'
ORDER BY trade_date DESC
LIMIT 30;

-- 查询大陆指数日线。
SELECT symbol, trade_date, open, high, low, close, volume, turnover, provider
FROM public.fact_mainland_index_daily_bar
WHERE symbol = 'SSE:000001'
ORDER BY trade_date DESC
LIMIT 30;

-- 查看最近同步任务；失败记录不会清除之前成功的数据。
SELECT category, status, started_at, completed_at, row_count, message
FROM public.sync_log
ORDER BY id DESC
LIMIT 50;
