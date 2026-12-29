# A/H 股数据采集与数据库实施记录

更新时间：2026-11-05。此文档记录已经在本机验证并实现的接口；并非全部 A/H 股票均已完成基本面回填。

## 现有架构

- 数据库：PostgreSQL `stock_analysis`，保留 A 股、港股、大陆指数、香港指数各自的日线、分钟、报价表。
- 统一证券关联：`dim_instrument.instrument_id`；关联财务、新闻、评级。
- 保留既有行情采集：`market_data.py`、`akshare_worker.py`、`app/jobs/market_sync.py`。
- 新业务模型：`app/models/business_extensions.py`，迁移 `20261105_0006`、`20261105_0007`。
- 新闻路由：`app/jobs/news_sync.py`；财报：`app/jobs/business_sync.py`；技术计算：`app/services/technical_service.py`。
- 所有金融数值按来源实际口径入库；未验证币种或精度的数值不写入。

## 已通过本机连通性验证的 RSSHub 路由

| 来源 | 路由 | 范围 |
|---|---|---|
| 财联社快讯 | /cls/telegraph | A/H |
| 财联社港股 | /cls/telegraph/hk | HK |
| 财联社公司公告 | /cls/telegraph/announcement | CN |
| 华尔街见闻 | /wallstreetcn/live | A/H |
| 华尔街见闻 A 股 | /wallstreetcn/live/a-stock | CN |
| 华尔街见闻港股 | /wallstreetcn/live/hk-stock | HK |
| 格隆汇快讯 | /gelonghui/live | A/H |
| 格隆汇股票文章 | /gelonghui/home/stock | A/H |

这些路由真实返回了 XML；开启采集前后仍需关注后续可用性。针对同一规范 URL 跨路由去重。
当前失败或未核实：`/zhitongcaijing`、`/zhitongcaijing/aqs`、`/zhitongcaijing/ajj`、`/panewslab/news` 返回 503；`/reuters/markets` 超时；`/stcn/gs` 返回 404；BusinessWire 和 FX168 未配置经验证的路由。
未成功的来源不添加虚构文章。新闻仅保存标题、摘要、链接、发布时间等元数据，不采集或再发布未经授权的全文。

## AKShare 已经验证的数据入口

| 目标 | 函数 | 表 |
|---|---|---|
| A 股财务摘要 | stock_financial_abstract | fact_financial_report / fact_financial_metric |
| A 股资产负债总计 | stock_balance_sheet_by_report_em | fact_financial_report / fact_financial_metric |
| A 股历史市值/PE/PB/PS | stock_value_em | fact_valuation_daily |
| A 股公司档案 | stock_profile_cninfo | dim_company_profile |
| A 股十大股东 | stock_gdfx_top_10_em | fact_shareholder_holding |
| 港股年度财务指标 | stock_financial_hk_analysis_indicator_em | fact_financial_report / fact_financial_metric |
| 港股资产负债总计 | stock_financial_hk_report_em | fact_financial_report / fact_financial_metric |
| 港股公司资料 | stock_hk_company_profile_em | dim_company_profile |

A 股股票调用以 6 位交易所代码为基础，港股以 5 位股票代码为基础。总资产和总负债属于不同报表来源；基本面查询接口会合并同一报告期的指标，但不合并不同报告期。
港股 `stock_hk_valuation_baidu` 的总市值单位未核实，暂不入库；股东数据也未假设能够通过 A 股接口取得。
报表 `quarter_ytd` 表示累计年初至报告期，不代表单季度净利润；财务币种与股票交易货币可能不同。

## 新增的物理表

| 表 | 唯一性或关联 |
|---|---|
| dim_company_profile | instrument_id PK |
| fact_shareholder_holding | instrument_id + report_date + holder_name + source_api 唯一 |
| fact_technical_indicator | instrument_id + as_of + interval + adjust_mode + indicator_code 唯一 |
| fact_technical_rating | instrument_id + as_of + interval + adjust_mode 唯一 |
| fact_news_sentiment | article_id + model_name + prompt_version 唯一；模型未确定前不填入假数据 |

原财务、估值、新闻表原样保留；新增 `fact_news_article.dedupe_key` 跨来源查询索引用于同一文章多路线去重。

## 使用命令：在 back 目录运行（PowerShell）

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head

# 单次采集新闻
.\.venv\Scripts\python.exe -m app.jobs.news_sync

# 每15分钟采集，须在单独终端中持续运行
.\.venv\Scripts\python.exe -m app.jobs.news_sync --schedule

# 已知股票的财务/估值/股东/公司资料
.\.venv\Scripts\python.exe -m app.jobs.business_sync --symbols 'SSE:601398,HKEX:00700'

# 资产负债表扩展数据，限量调用，某些接口较慢
.\.venv\Scripts\python.exe -m app.jobs.business_sync --balance-only --symbols 'SSE:601398,HKEX:00700'

# 计算最近有效数据的技术指标/三组评级
.\.venv\Scripts\python.exe -m app.jobs.technical_sync --symbols 'SSE:601398,HKEX:00700' --intervals '1D,1W,1M,1Y'

# 按市场、数据类别增量选缺少数据的股票，每批最多50只
.\.venv\Scripts\python.exe -m scripts.backfill_business_data --market CN --kind financial_metrics --limit 10 --dry-run
.\.venv\Scripts\python.exe -m scripts.backfill_business_data --market CN --kind financial_metrics --limit 10
.\.venv\Scripts\python.exe -m scripts.backfill_business_data --market HK --kind profile --limit 10

# 只读接口和数据库验收
.\.venv\Scripts\python.exe -m scripts.verify_business_data
```

批量任务限制频率，失败结果写入 `back/var/logs/business_*.jsonl`。不同来源可能存在频率限制、延迟、暂时失效，出错时不要生成零值或演示填充。

## 已启用的 HTTP 接口

- GET /api/v1/news （PostgreSQL 已有新闻时优先真实入库数据，异常时沿用旧回退逻辑）
- GET /api/v1/news/articles
- GET /api/v1/news/sources
- GET /api/v1/stocks/{symbol}/fundamentals
- GET /api/v1/stocks/{symbol}/financials
- GET /api/v1/stocks/{symbol}/shareholders
- GET /api/v1/stocks/{symbol}/technical-rating?interval=1D&adjust=none
- GET /api/v1/stocks/{symbol}/indicators?interval=1D&adjust=none
- 既有行情与四周期K线接口不变。

技术指标版本 `v1`，由项目日线 OHLCV 自行计算，不宣称与 TradingView 的技术评级完全一致；当年K历史样本不足时返回不可用而不猜测。技术评级不构成投资建议。
LLM 提供商未决定：仅建情绪结果结构，`fact_news_sentiment` 保持空表，未来接入模型时须保存型号、提示词版本、情绪标签和证据。


## 2026-11-05：按成交活跃度分批扩大数据覆盖

本轮操作已在本机 PostgreSQL 实际执行，保留原 A 股/港股历史行情、新闻及财务表结构，没有删除数据或重建行情表。

### 覆盖统计（以 distinct instrument_id 为单位）

| 市场 | 股票总数（含部分需进一步分类的证券） | 财务 | 公司资料 | 历史估值 | 十大股东 | 技术评级（日） |
|---|---:|---:|---:|---:|---:|---:|
| CN | 5570 | 39 | 39 | 39 | 39 | 39 |
| HK | 3147 | 39 | 39 | 0 | 0 | 39 |
| 合计 | 8717 | 78 | 78 | 39 | 39 | 78 |

截至本轮验收：
- `dim_company_profile`: 78；
- `fact_financial_report`: 619；
- `fact_financial_metric`: 3662；
- `fact_valuation_daily`: 56010；
- `fact_shareholder_holding`: 393；
- `fact_technical_indicator`: 3998；
- `fact_technical_rating`: 230；
- 新闻源 8、新闻文章 401、新闻股票关联 420（本轮未扩容）；
- LLM 情绪结果表仍为 0（未确认模型，不造假）。

本轮财务扩容从 7 CN + 7 HK 逐步增加到 39 CN + 39 HK；公司资料和日线评级同步覆盖这 78 只。技术评级按日/周/月计算，上市较短的证券因月线数据不足不会补造评级；年线评级在历史样本不足时仍不可用。

### 本轮改进

- 新增 `scripts/expand_coverage.py`：按数据库最新行情活跃度选择缺失标的，A 股先覆盖沪深普通公司，港股排除明显的 ETF/杠杆/反向产品；每批默认 12、最多 40 只，默认间隔 1.5 秒；记录单只成功/失败、进度和来源异常，并在错误达到阈值时停止。
- 新增 `scripts/expand_technical_coverage.py`：只对已有的历史行情计算三周期指标，不请求 AKShare，缓存于技术指标与评级事实表。
- 修复 AKShare 子进程 OpenBLAS 线程数过高造成的内存申请失败（单进程线程数设为 1）。原失败的 4 个公司档案及比亚迪档案均重试成功。
- 港股杠杆基金如 `HKEX:07552` 无公司财务数据，被过滤在后续候选名单之外；该基金未被写入虚假财报。
- 对来源返回的历史估值只保存实际可用交易日，例如刚上市的证券不会补出 1500 个虚假交易日。
- 记录表的 PostgreSQL 唯一键和 `ON CONFLICT DO UPDATE` 保证采集可重试，不会重复插入同一证券、交易日及报告期。

### 下一批运行命令（PowerShell，先 dry-run）

```powershell
cd 'D:\veiw agnet\back'
.\.venv\Scripts\python.exe -m scripts.expand_coverage --market CN --kind financial_metrics --limit 20 --dry-run
.\.venv\Scripts\python.exe -m scripts.expand_coverage --market CN --kind financial_metrics --limit 20
.\.venv\Scripts\python.exe -m scripts.expand_coverage --market HK --kind financial_metrics --limit 20
.\.venv\Scripts\python.exe -m scripts.expand_coverage --market CN --kind profile --limit 20
.\.venv\Scripts\python.exe -m scripts.expand_coverage --market HK --kind profile --limit 20
.\.venv\Scripts\python.exe -m scripts.expand_coverage --market CN --kind valuation_rows --limit 20
.\.venv\Scripts\python.exe -m scripts.expand_coverage --market CN --kind shareholder_rows --limit 20
.\.venv\Scripts\python.exe -m scripts.expand_technical_coverage --market CN --limit 30
.\.venv\Scripts\python.exe -m scripts.expand_technical_coverage --market HK --limit 30
.\.venv\Scripts\python.exe -m scripts.coverage_snapshot
```

当前未做港股估值和港股股东批量采集，因为对应单位、来源还没有验证；也暂不采集 BSE 北交所 353 个证券标识的财务数据，需先核验适配接口。注意新股票在完成财务报表后未必自动具备最新总资产/总负债（资产负债表采集是独立任务）。

### 验收
- `scripts.coverage_snapshot` 返回上述财务、公司资料、技术评级、估值及股东覆盖。
- `scripts.verify_business_data` 中健康接口、新闻、基本面、财务、股东、技术指标等 API 均 HTTP 200。
- `unittest discover -s tests -p test_business_data.py -v`：4/4 通过。
- 直接访问当前运行的 `localhost:8000`：寒武纪财务 7 个指标、腾讯类港股样本之外的小米财务 5 个指标、寒武纪日线评级与小米月线评级均正常读取真实 PostgreSQL 数据。
- 用户前端尚未就本轮新增的基本面与技术指标页面进行 E2E 验收；请勿等同于全站前端已完成接入。

## 2026-11-05：非 AI 数据缺口补全（第三阶段）

本次直接修改了本地 `D:\veiw agnet\back` 的采集和查询服务。**未改动 AI、新闻情绪和原有 A/H/指数日 K 表**。

### 核心数据来源与清洗口径

| 数据 | AKShare 函数 | 规则 |
|---|---|---|
| 沪深利润表 | `stock_lrb_em(date=YYYYMMDD)` | 批量读取营业总收入与净利润，金额 CNY，季度数值为当年累计（YTD） |
| 沪深现金流量 | `stock_xjll_em(date=YYYYMMDD)` | 批量读取经营活动现金流净额，单位 CNY，YTD |
| 北交所财务指标 | `stock_financial_abstract(symbol=920xxx)` | 个股采集，保留报告期、指标来源 |
| 北交所资产负债 | `stock_zcfz_bj_em(date=YYYYMMDD)` | 批量采集总资产、总负债及公告日期 |
| 北交所估值、股东 | `stock_value_em`；`stock_gdfx_top_10_em(symbol=bj920xxx,date=...)` | 复用 A 股统一估值表与十大股东表 |
| 港股历史估值 | `stock_hk_valuation_baidu(symbol,indicator,period)` | PE/PB 无量纲，总市值源单位亿港元，乘 1e8；与本地 HK 无复权日 K 交易日对齐，过滤假交易日 |
| 港股报告期财务 | `stock_financial_hk_analysis_indicator_em(symbol,indicator='报告期')` | 使用 DATE_TYPE_CODE 001年报/002半年YTD/003一季YTD/004三季YTD；财报币种原样保存 |
| A/BSE 分红 | `stock_fhps_detail_em` | 来源现金分红是每10股金额，转换为每1股；不虚构无股息股票 |
| 港股分红 | `stock_hk_dividend_payout_em` | 提取派息日、股息、币种；无法解析的现金分红不写成0 |
| 港股上市元数据 | `stock_hk_security_profile_em` | 上市时间、ISIN、板块、每手股数、证券类型 |

对于 `stock_lrb_em`/`stock_xjll_em` 2026-09-30 批量报告，来源分别返回 5222 条，匹配本地沪深 5213 只；源站不在本地维度中的证券被跳过。2026-06-30 匹配 5216，2026-03-31 匹配 5215，2025-12-31 匹配 5216，2025-09-30 匹配 5217。两大数据源各按 175 只/批、30 个 PostgreSQL 事务写入，所有批次均成功；不覆盖原已有逐股财报记录。

### 实际验收结果（本轮结束）

| 表 | 已有记录数 |
|---|---:|
| `fact_financial_report` | 54,992 |
| `fact_financial_metric` | 87,475 |
| `fact_valuation_daily` | 69,525 |
| `fact_shareholder_holding` | 513 |
| `dim_company_profile` | 98 |
| `dim_security_listing` | 20 |
| `fact_dividend_event` | 414 |
| `fact_technical_rating` | 312 |

证券覆盖（按 distinct instrument_id）：
- 沪深 CN（不含 BSE）：5217/5217 在财务报告表中至少有1条；详细公司档案39只、历史估值39只、股东39只、评级39只；
- BSE：353/353 至少有1条资产负债表报告；20只进一步有个股收入/利润资料；公司档案20只、历史估值12只、股东12只、技术评级32只；
- HK：39/3147有年度财务，18只补充最新多个报告期；历史估值18只，上市元数据19只，分红已在7只股票中找到记录；港股股东名册暂无已验证可免费批量抓取的完整源，接口返回 unavailable 而非编造。

质量检查：
- 港股估值不在历史日K交易日的记录 **0**；
- 分红现金为负 **0**；已解析现金但缺少币种 **0**；
- 港股若某交易日只有 PB/PE 没有市值，则市值保留 NULL；
- 日周月技术评分对历史不足标记 insufficient_history；年K评级无充足数据时不可用；
- BSE IPO 时间很短的股票因历史不足不会伪造技术指标。

### 新增文件与迁移

- `app/models/market_data_extras.py` 定义 `dim_security_listing`、`fact_dividend_event`；
- `migrations/versions/20261105_0008_listing_dividends.py` 已运行完成；
- `app/jobs/market_gap_sync.py` 新增数据来源适配及存储；
- `scripts/expand_market_gaps.py` 支持 market=CN、HK、BSE，按股票活跃度+缺失性分批采集，单只失败写入JSONL；
- `scripts/expand_technical_coverage.py` 增加 BSE 与参数校验；
- `scripts/bulk_mainland_financials.py` 沪深批量财务入库（默认批次175、单任务最多6000只）；
- `scripts/audit_gap_results.py` 验证分市场覆盖、HK 交易日、股息质量；
- `tests/test_market_gaps.py` 单元测试；
- `tests/test_market_gap_integration.py` 接口与数据库集成测试。

### 新增 FastAPI 查询接口

```text
GET /api/v1/stocks/HKEX:00700/valuation-history?limit=180
GET /api/v1/stocks/HKEX:00700/listing
GET /api/v1/stocks/HKEX:00700/dividends
GET /api/v1/stocks/SSE:600036/financial-trends?periods=8
GET /api/v1/stocks/BSE:920000/fundamentals
GET /api/v1/stocks/BSE:920000/technical-rating?interval=1D
```

`financial-trends` 按实际报告期归一财务指标，显式标记 `cumulative_ytd`；对标准历年 A 股，在最新YTD、上年全年、上年同期YTD齐全时计算营收/利润/经营现金流 TTM（不是任何报告期都输出 TTM），港股没有统一的财年规则时不自动计算。

### 继续批量扩展：PowerShell 手动运行

```powershell
cd 'D:\veiw agnet\back'

# 北交所剩余个股财务指标与档案
.\.venv\Scripts\python.exe -m scripts.expand_market_gaps --market BSE --kind financial_metrics --limit 30
.\.venv\Scripts\python.exe -m scripts.expand_market_gaps --market BSE --kind profile --limit 30

# 港股剩余历史估值、报告期、上市元数据
.\.venv\Scripts\python.exe -m scripts.expand_market_gaps --market HK --kind valuation_rows --limit 20
.\.venv\Scripts\python.exe -m scripts.expand_market_gaps --market HK --kind financial_periods --limit 20
.\.venv\Scripts\python.exe -m scripts.expand_market_gaps --market HK --kind listing --limit 20

# 沪深季度财务批量采集（按期手动执行；该数据源不含北交所）
.\.venv\Scripts\python.exe -m scripts.bulk_mainland_financials --report-date 20260930 --kind both

# A、HK、BSE 技术评级
.\.venv\Scripts\python.exe -m scripts.expand_technical_coverage --market BSE --limit 50

# 验收
.\.venv\Scripts\python.exe -m scripts.audit_gap_results
.\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_market_gap_integration.py' -v
```

港股 `shareholder_rows` 故意禁止在尚无经验证的完整持股来源时运行。已明确未实现的领域：港股十大股东完整一致披露；整套港股全市场估值/完整历史财务；沪深个股较完整的所有三大报表科目；全部353只 BSE 的利润及现金流明细；全市场上市类别的权威分类。后续建议优先完整化这些数据，按源站许可及限速分批操作。



## 非 AI 数据缺口修复与全市场回填（2026-11-05 晚间）

本轮采用增量修复，未清空 A/H 日 K 行情；用户未要求 AI，本次不增加模型调用。

### 新增和完善的能力

1. **港股历史估值**：`stock_hk_valuation_baidu` 按公司获取历史市值、PE(TTM)、PB。源数据包含日历日，因此必须与 `fact_hk_stock_daily_bar` 中真实的 `adjust_mode='none'` 交易日取交集，才允许写入 `fact_valuation_daily`。港股市场市值来源为“亿港元”，经过针对腾讯市值的单位核验后乘以 100,000,000 变成港元。无法获取的 PE/PB 等不伪造；例如部分新股只具备 PB。
2. **港股财务报告期**：`stock_financial_hk_analysis_indicator_em(..., indicator='报告期')`，根据来源 `DATE_TYPE_CODE` 区分年度、中期及季度累计数据；原始公司币种（包括 CNY 财报）保留在财务指标表，不以股票 HKD 交易币种替代。
3. **北交所**：`stock_financial_abstract`、`stock_profile_cninfo`、`stock_value_em` 适配 920xxx 证券。市场主分类仍为 CN、交易所前缀为 BSE。北交所资产负债表 `stock_zcfz_bj_em` 批量返回 355 行、匹配数据库 353 只证券，2026-09-30 报告期写入 706 个总资产/总负债指标。A 股利润表 `stock_lrb_em` 与现金流 `stock_xjll_em` 已在数据库中分别有 5,217 个股票标识的多期记录。注意这不等同于每个标的都有所有精细财务指标和公司档案。
4. **证券品类识别**：`dim_instrument.security_kind` 区分 `company`、`etf`、`leveraged`、`index`、`unknown`。显式识别的 ETF、反向杠杆产品不进入公司财报自动采集；无法确认的证券仍标记 `unknown`，不臆断为普通股票。
5. **持股与分红**：保留 `fact_shareholder_holding`；HK 股东名册尚无已核实的统一接口，`/shareholders` 返回状态 unavailable 与原因，不拿港股通/中央结算参与者当作公司控股股东。上市信息、ISIN、派息日期等使用 `dim_security_listing` 与 `fact_dividend_event` 保存。
6. **风险 Beta**：新增 `app/services/stock_statistics.py` 与 `/api/v1/stocks/{symbol}/risk-statistics`。使用股票、沪深300/恒生指数数据库日线，对齐最近最多 252 组日收益率，计算协方差/基准方差，并返回样本数、基准和计算日。BSE 也使用沪深300作市场代理基准，需结合其上市板块特点解读。未做复权调整的企业行为会影响结果；因此返回 `adjust_mode=none`。
7. **API 财报去重**：在 `/api/v1/stocks/{code}/financials` 对来自不同数据源的同一报告期合并展示，不在用户页面重复列出两三条同日财报；保留具体来源及币种可追溯。底层 `fact_financial_report` 的独立来源记录保留，不物理删除。
8. **迁移兼容**：保留已有 `20261105_0008_listing_dividends.py`，新增 `20261105_0009_security_kind.py` 并已成功执行，不重复使用 Alembic 版本号。

### 只读验收统计

| 市场段 | 目录数 | 公司档案 | 详细财务指标（摘要） | 至少一类财务报告 | 估值 | 估值含市值 | 股东 | 日线技术评级 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 沪深 A 股 CN | 5,217 | 39 | 39 | 5,217 | 39 | 39 | 39 | 39 |
| 北交所 BSE | 353 | 40 | 40 | 353 | 20 | 20 | 12 | 40 |
| 港股 HK | 3,147 | 39 | 39 | 39 | 42 | 42 | 0 | 39 |

库内记录：`fact_financial_report` 55,303，`fact_financial_metric` 89,343，`fact_valuation_daily` 81,165，`fact_shareholder_holding` 513，`fact_technical_rating` 336，`fact_dividend_event` 477，`dim_security_listing` 23。上述行数不是公司覆盖数或交易日数量。

验证结果：港股估值的非真实交易日数为 0；资产负债指标负数异常为 0；数据库所有已填的正式披露日期未晚于 2026-11-05。注意有些财报元数据缺失公告日期，不能以缺失日期推断已经公开。

### 分批任务（在 D:\\veiw agnet\\back 中运行）

```powershell
.\.venv\Scripts\python.exe -m scripts.expand_coverage --market HK --kind valuation_rows --limit 12 --dry-run
.\.venv\Scripts\python.exe -m scripts.expand_coverage --market HK --kind valuation_rows --limit 12
.\.venv\Scripts\python.exe -m scripts.expand_coverage --market HK --kind financial_periods --limit 12
.\.venv\Scripts\python.exe -m scripts.expand_coverage --market BSE --kind financial_metrics --limit 12
.\.venv\Scripts\python.exe -m scripts.expand_coverage --market BSE --kind profile --limit 12
.\.venv\Scripts\python.exe -m scripts.expand_coverage --market BSE --kind valuation_rows --limit 12
.\.venv\Scripts\python.exe -m scripts.expand_technical_coverage --market BSE --limit 30
.\.venv\Scripts\python.exe -m scripts.coverage_gaps
.\.venv\Scripts\python.exe -m scripts.verify_business_data
```

运行日志位于 `var/logs/expansion_*.jsonl`，对源站失败有断点续跑机制；所有请求有上限，不建议一次性对 8,717 个证券同时发起所有来源请求。

### 仍待解决

- 港股前十大股东：需由公司年报、港交所披露易正式文件中提取并核验；免费通用接口未验证，保持空缺与原因说明。
- BSE、港股细粒度财务与上市属性：仍要按批逐家补充；基础报表覆盖不代表 EPS/ROE/公司高管等均已覆盖。
- 部分新股历史数据不足、AKShare 偶发 JSONDecodeError：仅标记失败或缺值，不补造结果。
- 年 K 技术评分需要更多年线历史；日、周、月评分已按已存历史行情计算。
