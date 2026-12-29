# 后端数据服务

当前阶段范围为 A 股和港股行情：AKShare 在独立采集进程中读取数据，标准化后写入 PostgreSQL；FastAPI 只从数据库查询并保留现有 `/api/v1` 接口。市场页面不会在打开时触发 AKShare 外部请求。新闻 JSON 接口继续保留，RSSHub 采集在后续阶段接入。

## 本地启动

启动脚本使用 PowerShell 7（`pwsh.exe`）。首次启动时，`infra/ensure-postgres.ps1` 会从 EDB 官方源下载 PostgreSQL 17.11 Windows x64 二进制包，校验 SHA-256 后解压到项目的 `.runtime/postgresql`，并在本机回环地址启动。该方式不需要 Docker Desktop 或管理员权限；数据库文件、下载包和本机管理员密码均已加入 Git 忽略。

```powershell
.\start_all.bat
```

启动脚本首次运行时会创建 `back/.venv`，安装后端依赖，从 `.env.example` 创建本地 `back/.env`，配置本地数据库和运行 Alembic 迁移。也可以手动准备 Python 3.12 环境：

```powershell
py -3.12 -m venv back/.venv
back/.venv/Scripts/python.exe -m pip install -r back/requirements.txt
```

如数据库账号或端口不同，先修改 `back/.env` 中的 `DATABASE_URL`。本机数据库默认仅监听 `127.0.0.1`，数据目录位于 `.runtime/postgresql/data`。运行迁移和首次行情同步：

```powershell
Set-Location back
.venv/Scripts/python.exe -m alembic upgrade head
.venv/Scripts/python.exe scripts/sync_market_data.py --once
```

`--once` 默认回填前端已有 A 股清单、配置中的港股，以及大陆/香港指数报价；股票日 K 默认回填最近五年。可通过 `MARKET_SYNC_SYMBOLS` 增加港股代码，格式如 `HKEX:00700`。使用 `--quotes-only` 可只刷新报价，`--adjust qfq` 或 `--adjust hfq` 可采集对应复权口径。

要补齐数据库内全部 A 股和港股的最近五年不复权日线，在后端目录运行下列脚本。脚本先登记港股完整行情清单，再按两张股票维度表逐只回填，包含历史区间中的缺口；按原有唯一键更新，不删除既有数据。A 股在 16:00、港股在 16:30 前运行时，截止日采用前一天，避免把尚未结算的当日行情作为完整日线。

```powershell
# 按全部股票清单补齐日线，逐只结果保存在项目运行目录。
.venv/Scripts/python.exe scripts/backfill_stock_daily.py
# 中断后读取同一进度文件，跳过成功股票并重试失败和未完成股票。
.venv/Scripts/python.exe scripts/backfill_stock_daily.py --resume --skip-catalog
```

可用 `--markets CN` 或 `--markets HKEX` 分市场运行，`--report` 指定独立进度文件，`--symbols SSE:600000,HKEX:00700` 重试指定股票。续传要求起止日期与原进度文件相同，跨交易日或跨收盘结算边界时应使用新的进度文件。缺少来源数据或出现负数价格、成交量和成交额的股票保留原记录；来源自身的 OHLC 价格关系异常保留原值并记录到 `ohlc_warnings`，不擅自修改价格。失败项和实际库内数量均写入核验文件。

收盘后只补某一日起的缺口，可加 `--start-date YYYY-MM-DD --skip-catalog` 并使用新的 `--report` 文件。港股临时代码在东财和新浪均无数据时再尝试腾讯日线，来源保存在日行情事实表中。

数据库按 A 股股票、港股股票、大陆指数、香港指数分别建立维度表和报价/日 K/分钟事实表。指数目录会先写入维度层；暂时没有行情的指数不会出现在有报价接口中。表清单、主键和迁移说明见 [数据库分层设计](docs/database-design.md)。

之后从项目根目录运行 `start_all.bat` 启动 FastAPI 和前端。行情采集是独立进程，需另开终端运行：

```powershell
Set-Location back
.venv/Scripts/python.exe -m alembic upgrade head
.venv/Scripts/python.exe scripts/sync_market_data.py --schedule
```

调度进程启动时补取最近可用的分钟行情，并启动日线同步。工作日北京时间交易时段每 5 分钟采集一次一分钟行情，12:05 和 16:30 更新日线及报价；FastAPI worker 不会启动或重复执行采集任务。`back/start_collector.bat` 会确保 PostgreSQL 已启动、运行数据库迁移并启动该调度器。也可以使用 `docker compose -f infra/compose.yaml up -d postgres` 启动备用数据库；当配置端口已有 PostgreSQL 监听时，启动脚本会使用现有数据库。

## 行情 API

- `GET /api/v1/market/indices?market=CN`：大陆指数报价；`market=HKEX` 查询港股指数。
- `GET /api/v1/market/overview?market=CN`：指数、涨跌家数和对应市场本币成交额。
- `GET /api/v1/market/movers?market=CN&limit=10`：涨幅、跌幅和成交额排行。
- `GET /api/v1/stocks?market=CN&search=银行&page=1&page_size=20`：股票搜索和分页；`market=HKEX` 查询港股。
- `GET /api/v1/stocks/quotes?symbols=SSE:600036,HKEX:00700`：批量读取报价。
- `GET /api/v1/stocks/SSE:600036`：个股主数据与最近报价。
- `GET /api/v1/stocks/SSE:600036/bars?interval=1D&adjust=none`：日 K；`interval` 支持 `1D`、`1W`、`1M`、`1Y`，`adjust` 支持 `none`、`qfq`、`hfq`。
- `GET /api/v1/market/indices/SSE:000001/bars?period=1年`：指数历史 K。
- `GET /api/v1/market/indices/SSE:000001/bars?period=1天`：最近交易日的一分钟指数行情。
- `GET /api/v1/stocks/HKEX:00700/bars?interval=1m&adjust=none`：最近交易日的一分钟个股行情，A 股同样支持；分钟接口只提供不复权口径。

股票日 K 的唯一键为证券代码、交易日期和复权方式。周 K、月 K 和年 K 均由同一复权口径的日 K 聚合，当前周/月/年的 K 线标为未完成。数据库缺少请求的复权口径时，API 返回明确错误，不会在页面请求中临时抓取上游数据。

A 股日 K 和报价的成交量统一按股保存；港股成交量按 AKShare 返回的股数保存。港股指数历史回填默认选择主要恒生指数，若需指定其他指数，可在 `back/.env` 的 `MARKET_SYNC_INDEX_SYMBOLS` 中填写接口返回的 `HKEX:<代码>` 列表。港股指数当前按日 K 展示。

所有行情响应包含 `data_mode`、`provider`、`source_api`、`fetched_at`、`as_of` 和 `warning`。数据库中行情超过 `MARKET_STALE_AFTER_HOURS` 后标记为 `stale_cache`。数据库不可用时，A 股市场卡片可以回退到项目原有静态快照并标记 `local_fallback`；港股无静态回退数据时返回服务不可用。

## 一分钟行情

分钟数据按资产和市场分别保存在 `fact_a_stock_intraday_bar`、`fact_hk_stock_intraday_bar`、`fact_mainland_index_intraday_bar`、`fact_hk_index_intraday_bar`，以标的代码和分钟时间唯一约束更新。接口按沪港交易日历选择交易日：非交易日或开盘前显示上一交易日最后交易时段；开盘后只返回当天，尚未采集时显示空图。数据按真实时间升序、去重，时区为 `Asia/Shanghai`，同时返回交易日、前收盘价、OHLC 完整性和未来交易时段的横轴留白。午休不补造价格，来源开盘价为零或缺失时保存为 NULL，前端禁用蜡烛图。

内地指数和 A 股优先使用 `stock_zh_a_minute`，东方财富分钟接口备用；港股个股使用 `stock_hk_hist_min_em`。这些来源只覆盖近期数据、可能有延迟。香港指数尚无本项目已核验的分钟接口，返回 `data_mode=unavailable` 和明确提示。个别品种采集失败时保留旧记录，不以其他品种或示例数据替代。

手动补取分钟行情（在 PowerShell 7 中执行）：

```powershell
# 从后端目录补取全部跟踪品种；不传代码时读取已有配置。
.venv/Scripts/python.exe scripts/sync_intraday.py
# 也可仅更新指定品种，避免重复采集整份清单。
.venv/Scripts/python.exe scripts/sync_intraday.py --symbols SSE:000001,SSE:600036,HKEX:00700
```

数据库结构与 DataGrip 查看步骤见 [数据库设计说明](docs/database-design.md)，常用只读 SQL 见 [DataGrip 查询](docs/datagrip-queries.sql)。本阶段无需 Redis；数据库负责持久化，前端请求不触发上游采集。

### 开市触发与增量推送（2026-11-06）

`start_all.bat` 和 `back/start_back.bat` 会调用 `infra/start-market-collector.ps1`，隐藏启动独立采集进程。该进程使用 PostgreSQL 会话锁防止重复运行；日志在 `back/var/logs/minute-collector.*.log`。开市后每十秒尝试更新真实分钟记录，日历判断节假日、午休和香港半日市。来源调用较慢时跳过重叠轮次；午间 12:05、收盘后 16:30 继续同步报价和日线。服务重启时先补当前允许展示的交易时段。

前端通过 `/api/v1/market/intraday/stream?kind=index&symbol=SZSE%3A399001` 订阅 SSE。接口每三秒读取数据库，仅发送新增或修订分钟；首次连接、重连、跨交易日和跨上午/下午时段发送完整快照。观看中的证券通过短期文件交给独立采集器优先处理，关闭页面三分钟后过期。Web 请求不直接调用上游。

整组指数卡片与选中图表分别更新：前端每三秒读取全部指数报价，单个请求未结束时跳过重叠请求；后台开市期间每分钟独立同步大陆与香港指数现货。分钟采集同时覆盖大陆指数目录，观看中的证券优先。即使切换到其他指数或历史周期，未选中的卡片仍更新。来源暂缺的品种保留带原时间的快照，不能把其他指数曲线代入。

指数卡片盘中使用带时间戳的分钟值，休市优先使用对应交易日的完整日线；日涨跌以此前已完成的日线收盘为基准。旧的无交易时间快照明确标为采集快照，不能当成昨收。2026-11-05 深证成指已与国证指数官方数据核对：收盘 11471.0938，页面两位小数 11471.09，涨幅 1.19%。

当前接入的是分钟行情，十秒采集和三秒推送不代表逐笔行情。2026 年的交易日历已验证；后续年度应随官方安排更新 `exchange-calendars`，不要以工作日推算证券交易日。

## 当前数据边界

AKShare 的报价和历史 K 线已独立于请求接口。财务指标、行业筛选、技术评分、新闻情绪和综合分析尚未接入真实来源，接口不会以演示数据填充这些字段。A 股和港股的成交额分市场币种返回，不做跨币种相加。

## 新增财务、新闻与技术评级服务（2026-11-05）

现有行情表和采集器保持不变。已加入 A/H 公司资料、财务与估值、A 股十大股东、RSSHub 新闻采集、新闻与证券关联、技术指标和三类技术评级。所有分析均有来源及时间字段；不虚构未接入的港股估值、股东数据和 AI 情绪评分。

* 数据源路由、数据库表与验收命令：见 [业务数据实施记录](docs/business-data-implementation.md)。
* 单次新闻同步：`.venv\Scripts\python.exe -m app.jobs.news_sync`。
* 连续新闻同步：运行 `start_news_collector.bat`，每 15 分钟同步一次；这是与行情采集器不同的独立进程。
* 财务/估值单只股票：`.venv\Scripts\python.exe -m app.jobs.business_sync --symbols 'SSE:601398,HKEX:00700'`。
* 批量分市场回填（限速）：`.venv\Scripts\python.exe -m scripts.backfill_business_data --market CN --kind financial_metrics --limit 10`。
* 技术计算：`.venv\Scripts\python.exe -m app.jobs.technical_sync --symbols 'SSE:601398,HKEX:00700' --intervals '1D,1W,1M,1Y'`。
* 只读回归验收：`.venv\Scripts\python.exe -m scripts.verify_business_data`。

## 分批扩大数据覆盖（已验证）
运行 `.venv\Scripts\python.exe -m scripts.expand_coverage --market CN --kind financial_metrics --limit 20 --dry-run` 预览活跃且尚无数据的股票；移除 `--dry-run` 后按固定批次顺序入库。港股改为 `--market HK`，数据类型可选 `profile`、`financial_metrics`；A 股另可选 `valuation_rows`、`shareholder_rows`。技术评级使用 `.venv\Scripts\python.exe -m scripts.expand_technical_coverage --market CN --limit 30` 或 `--market HK`。完整验收与异常说明在 `docs/business-data-implementation.md`。

## A股、港股、北交所数据扩容（2026-11-05）

已落地 `20261105_0008` 增量迁移（证券上市资料与分红事件），并补齐以下非AI功能：

- 沪深市场：`scripts/bulk_mainland_financials.py` 对 2025-09/12、2026-03/06/09 五个报告期批量采集营收、净利润、经营现金流，绝大多数 5217 只沪深股票均覆盖，来源分别是 AKShare 的 `stock_lrb_em` 和 `stock_xjll_em`；按报告期和来源幂等入库。
- 北交所：`app/jobs/market_gap_sync.py` 针对 353 个证券批量采集多个报告期总资产与总负债；首批个股有更多财务、股东、估值和技术指标。无需重建原A股行情表。
- 港股：从 `stock_hk_valuation_baidu` 采集历史总市值、PE、PB（市值的“亿港元”统一换算为港元，并按数据库交易日过滤），公司上市资料、真实分红和较新的报告期财务数据均入库；未验证的港股股东名册保持缺失。
- 新API：`GET /api/v1/stocks/{symbol}/valuation-history`、`/listing`、`/dividends`、`/financial-trends`；仅针对财年口径明确的A股计算有证据的TTM。
- 手动分批工具：`python -m scripts.expand_market_gaps --market HK --kind valuation_rows --limit 20`，`--market BSE --kind financial_metrics --limit 20`；先加 `--dry-run` 可只读预览。
- 数据/接口/质量验收：`python -m scripts.audit_gap_results` 和 `python -m unittest discover -s tests -p test_market_gap_integration.py -v`。

见完整说明 `docs/business-data-implementation.md`。本次未接入或修改AI模型、AI情绪任务；前端页面是否调用新增接口需单独联调验收。


## 全市场详细基本面自动回填（2026-11-06）

全市场不限批次数的断点续跑器：`scripts/full_market_fundamentals.py`；本机进程启动脚本：`scripts/start_full_market.ps1`。按 A 股、北交所、港股覆盖缺失的详细财务、公司简介、估值、上市资料、股东（仅有可信来源的 A 股）、分红、技术指标。任务进度及错误在 `var/full_market_fundamentals_status.json`、`var/full_market_fundamentals.sqlite3`、`var/logs/full_market_*.jsonl`。

- 启动：`powershell -ExecutionPolicy Bypass -File .\scripts\start_full_market.ps1`
- 查看：`.\.venv\Scripts\python.exe -m scripts.full_market_fundamentals --status`
- 停止：`.\.venv\Scripts\python.exe -m scripts.full_market_fundamentals --stop`
- 覆盖核查：`.\.venv\Scripts\python.exe -m scripts.coverage_gaps`
- 更多说明：`docs/full-market-fundamentals.md`

这不是后台云任务；需本机保持运行。没有固定股票数/批次数上限，但单一进程使用 3 秒最小 API 间隔、退避重试、错误冷却，避免无节制发请求。AI 保持未配置。
