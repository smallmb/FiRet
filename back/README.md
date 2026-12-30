# FiReT 后端数据与 AI 服务

基于 **Python 3.12 + FastAPI + SQLAlchemy 2.0 + PostgreSQL 17** 的金融数据与投研后端服务，覆盖 A 股与港股行情、公司基本面、技术指标评级、新闻事件分析及 AI 研究助手接口。

## 架构概览

后端采用读写分离与单向依赖分层：

- **`app/entrypoints/api/`**：FastAPI HTTP 路由层，提供 `/api/v1` 只读查询、分时 SSE 推送、AI 助手与系统设置接口，不直接请求外部行情源。
- **`app/entrypoints/workers/`**：独立后台采集与计算进程（行情、延时快照、公司基本面、技术指标、行业分类、新闻快讯与定时核验）。
- **`app/modules/`**：按业务域聚合的核心规则与数据仓储（`quotes`、`instruments`、`fundamentals`、`classification`、`macro`、`market_analysis`、`news`、`technical`、`data_sources`、`copilot_research`）。
- **`app/adapters/`**：外部协议与服务适配（AKShare、RSSHub、OpenAI 兼容 AI SDK 桥接 `news_ai/`、SearXNG 联网搜索等），不直接写业务表。
- **`app/platform/`**：数据库连接池、交易日历与分布式锁等通用基础设施。

详细架构、数据库表结构与 AI 接入说明参见根目录 [技术文档索引](../docs/README.md)。

## 环境准备与启动

### 1. 数据库初始化

全新 PostgreSQL 17 空库请按 [数据库部署说明](docs/database-deployment.md) 导入建表脚本 `docs/schema.sql`。也可通过根目录的 `infra/compose.yaml` 启动容器化 PostgreSQL：

```powershell
docker compose -f infra/compose.yaml up -d postgres
```

已有数据库升级统一通过 Alembic 执行：

```powershell
Set-Location back
.venv/Scripts/python.exe -m alembic upgrade head
```

### 2. 安装依赖与配置环境变量

准备 Python 3.12 与 Node.js 22.12+，复制 `back/.env.example` 为 `back/.env` 并配置 `DATABASE_URL`：

```powershell
# 创建虚拟环境并安装 Python 依赖
py -3.12 -m venv back/.venv
back/.venv/Scripts/python.exe -m pip install -r back/requirements.txt

# 安装 AI SDK 桥接依赖
npm ci --prefix back/app/adapters/news_ai
```

### 3. 启动 API 服务

```powershell
Set-Location back
.venv/Scripts/python.exe main.py
```

服务默认监听 `http://127.0.0.1:8000`，健康检查入口为 `GET /health` 与 `GET /api/v1/health`。前端启动说明见 [前端应用说明](../stock-analysis-web/README.md)。

## 独立采集进程

行情、基本面、技术指标与新闻均由独立进程运行，通过 PostgreSQL 锁与任务队列保障并发安全与幂等写入：

```powershell
Set-Location back
# 股票与指数行情调度
.venv/Scripts/python.exe -m app.entrypoints.workers.stock --schedule
.venv/Scripts/python.exe -m app.entrypoints.workers.index --schedule
.venv/Scripts/python.exe -m app.entrypoints.workers.delayed --schedule

# 公司基本面与技术评级队列
.venv/Scripts/python.exe -m app.entrypoints.workers.company --continuous --min-interval 1
.venv/Scripts/python.exe -m app.entrypoints.workers.technical --continuous --min-interval 3

# 行业分类与新闻采集
.venv/Scripts/python.exe -m app.entrypoints.workers.industry --schedule
.venv/Scripts/python.exe -m app.entrypoints.workers.news --schedule
```

## 核心接口分类

| 模块 | 代表路径 | 说明 |
| --- | --- | --- |
| 市场与行情 | `/api/v1/market/overview`、`/indices`、`/movers`、`/breadth`、`/stocks`、`/stocks/{code}/bars` | 市场概览、涨跌榜、市场广度、选股筛选、日/周/月/年 K 与 1 分钟行情 |
| 分时推送 | `/api/v1/market/intraday/stream` | 基于 SSE 的增量分时数据推送 |
| 财务与技术 | `/api/v1/stocks/{code}/fundamentals`、`/financials`、`/financial-trends`、`/valuation-history`、`/dividends`、`/shareholders`、`/technical-rating`、`/indicators` | 公司资料、财务报表、估值历史、分红、股东与三类技术评级 |
| 宏观与行业 | `/api/v1/market/analysis`、`/sectors`、`/industries`、`/macro`、`/indices/{symbol}/constituents` | 板块与行业统计、指数成分股与宏观经济观测 |
| 新闻与事件 | `/api/v1/news`、`/news/articles`、`/stocks/{code}/news`、`/stocks/{code}/sentiment`、`/events/{event_id}/similar`、`/connections` | 新闻流、个股新闻、结构化情绪分析、历史相似事件与跨公司关系 |
| AI 研究助手 | `/api/v1/assistant`、`/copilot/threads`、`/copilot/skills`、`/copilot/suggestions` | 流式研究对话、多会话管理、研究技能目录与追问建议 |
| 系统与配置 | `/api/v1/model-settings`、`/api/v1/web-search`、`/api/v1/collectors/health`、`/recovery` | 模型配置、联网搜索配置、采集健康检查与启动恢复开关 |

## 测试验证

在 `back` 目录下执行单元测试与架构边界回归检查：

```powershell
Set-Location back
# 架构分层依赖守卫测试
.venv/Scripts/python.exe -m unittest tests/test_architecture.py -v
# 运行测试套件
.venv/Scripts/python.exe -m unittest discover -s tests -v
```
