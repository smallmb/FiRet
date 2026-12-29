# 市场数据数据库分层设计

## 设计边界

数据库按资产类别和市场隔离：A 股股票、港股股票、中国大陆指数、中国香港指数各有独立维度表和行情事实表。API 层再把这些物理表拼成统一响应，不让前端依赖具体表名。

维度表保存相对稳定的标的资料；事实表保存按时间变化的采集结果。每条行情记录都保留来源、接口标识和本地采集时间，原始市场代码保留在各自维度中。

## 表清单

| 层 | 市场 | 表 | 内容 |
|---|---|---|---|
| 维度 | A 股股票 | `dim_a_stock` | 代码、名称、交易所、币种、行业和有效状态 |
| 维度 | 港股股票 | `dim_hk_stock` | 代码、名称、交易所、币种、行业和有效状态 |
| 维度 | 大陆指数 | `dim_mainland_index` | 指数代码、来源名称、展示别名、编制/交易市场、分类和计价单位 |
| 维度 | 香港指数 | `dim_hk_index` | 指数代码、来源名称、展示别名、市场、分类和计价单位 |
| 行情事实 | A 股股票 | `fact_a_stock_quote`、`fact_a_stock_daily_bar`、`fact_a_stock_intraday_bar` | 最新报价、日 K、分钟行情 |
| 行情事实 | 港股股票 | `fact_hk_stock_quote`、`fact_hk_stock_daily_bar`、`fact_hk_stock_intraday_bar` | 最新报价、日 K、分钟行情 |
| 行情事实 | 大陆指数 | `fact_mainland_index_quote`、`fact_mainland_index_daily_bar`、`fact_mainland_index_intraday_bar` | 最新报价、日 K、分钟行情 |
| 行情事实 | 香港指数 | `fact_hk_index_quote`、`fact_hk_index_daily_bar`、`fact_hk_index_intraday_bar` | 最新报价、日 K、分钟行情 |
| 运维 | 共用 | `sync_log`、`alembic_version` | 同步任务记录和迁移版本 |
| 统一证券维度 | A 股、港股、两地指数 | `dim_instrument` | 为财务、新闻和后续分析提供统一 `instrument_id` |
| 财务基本面 | A 股、港股 | `fact_financial_report`、`dim_financial_metric`、`fact_financial_metric`、`fact_valuation_daily` | 报告元信息、指标字典、报告期指标值和每日估值 |
| 新闻资讯 | A 股、港股新闻 | `dim_news_source`、`fact_news_article`、`rel_news_stock` | 来源配置、新闻元数据及新闻与证券的多对多关联 |

## TradingView 板块、行业与股票归属

中国股票分类单独使用 `tradingview_cn` 分类方案，不依赖 FactSet。目录在分类同步时写入，页面读取时不重新扫描全市场行情：

| 表 | 用途 | 本方案中的记录 |
|---|---|---|
| `dim_industry_scheme` | 分类体系来源及口径 | `tradingview_cn`，记录 TradingView 页面、中文语言、市场范围和同步时间 |
| `dim_industry` | 板块和行业的树形维度目录 | `node_type='sector'` 为板块；`node_type='industry'` 为行业；行业通过 `parent_id` 指向板块。当前目录有 20 个板块和 118 个行业 |
| `rel_instrument_industry` | 股票到当前分类节点的归属关系 | 按 `instrument_id + scheme_code` 保存一只股票在 TradingView 方案下的当前行业；板块由行业的 `parent_id` 得出 |
| `dim_instrument` | 统一股票标识 | 用 `instrument_id` 将归属关系连接到股票维度及报价事实 |
| `fact_industry_daily` | 板块与行业统计快照 | 以 `industry_id + trade_date + session_code` 唯一；分别保存午盘 `AM` 和收盘 `PM` 的 TradingView 统计 |

页面请求按层级下钻：

1. `GET /api/v1/market/sectors?market=CN` 只读取板块目录和每个板块最近一次已采集的统计快照。
2. `GET /api/v1/market/industries?market=CN&sector_id={板块ID}` 读取该板块下的行业标题及对应统计快照。
3. `GET /api/v1/market/industries/{行业ID}/stocks?market=CN&limit=100&offset=0` 只分页读取该行业股票及报价字段。
4. 点击单只股票后再调用 `/api/v1/stocks/{交易所:代码}` 获取股票详情。

板块与行业目录由迁移初始化，后续 TradingView 分类同步任务负责更新目录和关系；普通页面请求不触发历史收益计算或全市场行情聚合。TradingView 中文公开概览页提供板块和行业的总市值、指示股息率、涨跌幅、成交量及成分数量，统计由采集任务直接读取后写入 `fact_industry_daily`。事实表以“分类节点 + 交易日 + 时段”保存午盘（`AM`）和收盘（`PM`）快照，采集任务在北京时间 11:35 和 15:05 运行；API 对每个节点读取最近一条成功快照，因此次日开盘前、节假日和周末继续显示上一交易时段的数据。

## 关键约束

- 所有事实表通过 `symbol` 外键关联对应的维度表，不能写入无主数据的行情。
- 最新报价事实表以 `symbol` 为主键，每个标的只保留最近一次成功采集值。
- 股票日 K 以 `symbol + trade_date + adjust_mode` 唯一；指数日 K 以 `symbol + trade_date` 唯一。
- 分时事实以 `symbol + bar_time` 唯一，并有按标的、交易日、时间读取的索引。
- 股票复权方式只放在股票日 K 中；指数和股票行情分表后，不再使用 `instrument_kind` 区分资产类型。
- 未取得行情的指数可以先进入维度表；没有报价事实的标的不会从“有行情”接口返回。
- 指数同时保存数据源原名和项目展示别名，避免中文名称规范化覆盖来源原始名称。
- `dim_instrument` 以证券类型和系统代码组成自然唯一键；目前的数据库迁移已从四张市场维度表回填该表，后续采集应在同一事务内同步维护它。
- 财务报告和每日估值分别建表：财务指标按报告期保存，市值与估值倍数按交易日保存；报表来源与原始链接保留以支持溯源。
- 新闻只保存来源、标题、摘要、原文链接和采集时间，不将 RSS 摘要当成完整正文；同一新闻可以通过 `rel_news_stock` 关联多只证券。
- 日线、估值和报告数据都通过 `instrument_id` 关联统一证券维度；原有行情表保持市场分层，不迁移其行情外键。

## 迁移策略

迁移将旧 `security`、`market_index` 维度，以及旧报价、日 K、分时数据按市场复制到新表。复制完成后旧混合表退役，`sync_log` 和 `alembic_version` 保留。迁移运行在 PostgreSQL 事务中；回退时把新表数据合并回旧结构。

AKShare 指数目录是维度资料来源，不以一次报价是否成功决定指数是否存在。大陆目录使用指数分类接口和已确认的指数代码；当前没有报价的条目可以保存在维度层，报价恢复后再出现在行情列表。

## 财务与新闻扩展

第一批迁移新增 `dim_instrument`、`fact_financial_report`、`dim_financial_metric`、`fact_financial_metric`、`fact_valuation_daily`、`dim_news_source`、`fact_news_article` 和 `rel_news_stock`。迁移只创建空业务事实表、预置基础财务指标字典，并从现有四类证券维度复制统一证券标识；不会伪造财报、估值或新闻记录。

新闻来源配置默认关闭，待本地 RSSHub 路由和来源可用性验证后再启用。第二批再增加技术评级与新闻情绪结果，AI 分析任务、报告和证据关系留到模型接口确定后添加。

