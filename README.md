<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/firet-logo-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/media/firet-logo-light.svg" />
  <img alt="FiReT Workspace" src="docs/media/firet-logo-dark.svg" width="320" />
</picture>

<br />

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-async-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Vue](https://img.shields.io/badge/Vue-3.5-4FC08D?style=flat-square&logo=vue.js&logoColor=white)](https://vuejs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-6.0-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)](docs/Docker部署指南.md)
[![License](https://img.shields.io/badge/License-MIT-F59E0B?style=flat-square)](LICENSE)

<h3>面向 A 股与港股的金融数据研究与 AI 代理工作台</h3>

将市场全景、个股深度资料、财经新闻流与上下文感知的 AI 研究助手融合在同一工作空间。<br />
随时围绕当前证券、时间区间与真实数据开展多步工具调用与结构化分析。

[核心能力](#核心能力) · [界面一览](#界面一览) · [系统架构](#系统架构) · [Docker 一键部署](#docker-一键部署) · [本地开发](#本地开发) · [文档导航](#文档导航)

</div>

<br />

<div align="center">
  <img src="docs/media/assistant.png" alt="FiReT 个股研究与 AI 研究助手分栏" width="100%" />
  <br />
  <sub>在任意证券页面唤起侧栏或浮窗 AI 研究助手，实时联动当前标的与业务查询工具</sub>
</div>

---

## 核心能力

| 模块 | 能力概览 |
| --- | --- |
| **双市场全景** | 覆盖中国大陆（A 股）与中国香港（港股）主要指数、走势分时、AntV G2 市场广度、社区趋势、多维排行与宏观经济指标；内置分市场缓存、同构骨架屏与局部变动数字闪烁 |
| **个股深度研究** | 聚合多周期 K 线/分时、复权切换、三大财务报表与关键指标、同业对比、技术指标信号、季节性表现与公告文档 |
| **新闻流与事件分析** | 多源财经快讯聚合、相似报道归并、自选股与证券代码筛选、分栏/全屏阅读器及 AI 情绪与历史事件影响分析 |
| **AI 研究助手** | 基于 Vercel AI SDK 与 `ToolLoopAgent`，通过只读业务工具直接检索行情、财报、技术面、新闻与联网搜索结果，展示完整思考与工具调用轨迹，支持会话持久化与研究技能扩展 |
| **设置与可观测性** | 分组式设置中心，支持深浅主题、红涨绿跌/绿涨红跌配色、数字闪烁与界面密度偏好、OpenAI 兼容模型配置、跨平台凭据加密与采集器健康监控 |

---

## 界面一览

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/media/market.png" alt="FiReT 市场总览页面" width="100%" />
      <br />
      <b>市场总览 · 主要指数与广度分析</b>
    </td>
    <td width="50%" align="center">
      <img src="docs/media/news.png" alt="FiReT 财经新闻流与分栏阅读" width="100%" />
      <br />
      <b>财经新闻流 · 多源聚合与分栏阅读</b>
    </td>
  </tr>
</table>

<details>
<summary>查看更多界面截图（个股多周期行情与同业对比）</summary>
<br />
<div align="center">
  <img src="docs/media/stock.png" alt="FiReT 个股详情与多周期走势" width="100%" />
</div>
</details>

> 截图来自本地运行环境；行情与新闻随数据源及采集周期更新，仅作功能展示，不代表实时报价。

---

## 系统架构

FiReT 后端采用**模块化单体（Modular Monolith）**架构：外部数据源协议、模型桥接与联网检索隔离在 `adapters/`，领域规则与存储归属各自业务模块，前端通过 Vue 3 单页应用与后端 REST / SSE 接口通信。

```mermaid
flowchart LR
  subgraph Web["Vue 3 + TypeScript 工作台"]
    UI["市场全景 / 个股研究 / 新闻流 / 设置中心"]
    CopilotUI["AI 研究助手侧栏 (Assistant UI)"]
  end

  subgraph Backend["FastAPI 模块化单体"]
    API["HTTP / SSE 入口层"]
    Modules["业务模块 (Market / Stocks / News / Copilot)"]
    Adapters["外部适配器 (AKShare / RSSHub / SearXNG)"]
    Bridge["Node.js AI 桥接层 (Vercel AI SDK)"]
  end

  subgraph Storage["存储与后台服务"]
    PG[("PostgreSQL 17")]
    SQLite[("SQLite WAL 会话库")]
    Workers["独立采集 Worker"]
  end

  UI --> API
  CopilotUI --> API
  API --> Modules
  Modules --> PG
  Modules --> SQLite
  Modules --> Bridge
  Bridge --> Modules
  Workers --> Adapters --> PG
```

---

## 快速开始

### Docker 一键部署

支持通过 Docker Compose 启动完整前后端、PostgreSQL 数据库，以及按需开启后台采集器与自托管 SearXNG 检索。

```bash
# 1. 准备环境变量配置（按需修改数据库密码与加密主密钥）
cp .env.docker.example .env.docker

# 2. 构建并启动核心服务（PostgreSQL + 自动迁移 + FastAPI + Nginx 前端）
docker compose --env-file .env.docker up -d --build

# 可选：同时启用后台行情/新闻采集与联网搜索
docker compose --env-file .env.docker --profile collectors --profile search up -d --build
```

启动后访问 [http://localhost:8080](http://localhost:8080)，在右上角 **设置 → 模型配置** 填入 OpenAI 兼容接口地址与 API Key 即可使用 AI 助手。详细运维参数见 [Docker 部署指南](docs/Docker部署指南.md)。

### 本地开发

环境要求：**Python 3.12+**、**Node.js 22.12+**、**PostgreSQL 16/17**。

1. 复制 `back/.env.example` 为 `back/.env`，填入本机 `DATABASE_URL` 连接串。
2. 安装依赖、执行迁移并启动后端：

```powershell
py -3.12 -m venv back/.venv
back/.venv/Scripts/python.exe -m pip install -r back/requirements.txt
npm ci --prefix back/app/adapters/news_ai
npm ci --prefix stock-analysis-web

Set-Location back
.venv/Scripts/python.exe -m alembic upgrade head
.venv/Scripts/python.exe main.py
```

3. 在新终端启动前端开发服务：

```powershell
Set-Location stock-analysis-web
npm run dev -- --host 127.0.0.1 --port 5174
```

打开 [http://127.0.0.1:5174](http://127.0.0.1:5174) 即可进入工作台。行情与新闻采集、回填脚本说明见 [后端说明](back/README.md)。

---

## 技术栈

| 层次 | 技术选型 |
| --- | --- |
| **前端工作台** | Vue 3.5、TypeScript、Vite 8、Tailwind CSS v4、Pinia、Vue Router、Reka UI、Lightweight Charts、AntV G2 |
| **AI 交互与编排** | Vercel AI SDK、Assistant UI Vue、OpenAI 兼容模型接口、`SKILL.md` 研究技能体系 |
| **后端与数据** | Python 3.12、FastAPI、SQLAlchemy 2.0、Alembic、PostgreSQL 17、SQLite WAL、AKShare、TA-Lib |
| **部署与安全** | Docker Compose、Nginx SSE 反代、Fernet / DPAPI 凭据加密、SSRF 防护与请求脱敏 |

---

## 项目结构

```text
├── stock-analysis-web/       # Vue 3 + TypeScript 前端工作台
├── back/
│   ├── app/
│   │   ├── adapters/         # 外部数据源、联网搜索与 Node.js AI 桥接
│   │   ├── entrypoints/      # FastAPI 路由、CLI 与采集任务入口
│   │   ├── modules/          # 市场、个股、新闻、AI 会话等业务模块
│   │   └── platform/         # 数据库、配置、凭据加密与通用基础设施
│   ├── migrations/           # Alembic 数据库迁移脚本
│   └── tests/                # 后端单元测试与架构边界测试
├── infra/docker/             # Nginx 反代、采集守护与 SearXNG 配置
├── docs/                     # 架构、数据库、AI 与部署文档
└── docker-compose.yml        # 全栈容器编排
```

---

## 文档导航

| 文档 | 说明 |
| --- | --- |
| [技术文档总索引](docs/README.md) | 全部设计与运行文档目录 |
| [系统架构与数据采集](docs/系统架构与数据采集.md) | 模块边界、数据源口径与 15 分钟延时发布规则 |
| [数据库设计](docs/数据库设计.md) | 核心表结构、索引与数据归属说明 |
| [Docker 部署指南](docs/Docker部署指南.md) | 容器编排、环境变量、Profile 与生产运维 |
| [AI SDK 接入规范](docs/AI%20SDK接入规范.md) | Vercel AI SDK、工具注册与会话持久化约定 |
| [AI 技能运行机制](docs/AI技能运行机制.md) | 研究技能目录结构与多步骤工具编排 |
| [新闻情绪与事件分析](docs/新闻情绪与事件分析.md) | 新闻去重、情绪评估与历史事件对照机制 |
| [联网搜索接入](docs/联网搜索接入.md) | SearXNG 与外部检索服务配置 |
| [前端说明](stock-analysis-web/README.md) / [后端说明](back/README.md) | 前后端开发脚本、测试与采集命令 |

---

## 质量检查

```powershell
# 前端单元测试与生产构建
Set-Location stock-analysis-web
npm run test:unit
npm run build

# 后端单元测试与架构边界校验
Set-Location ../back
.venv/Scripts/python.exe -m unittest discover -s tests -v
```

---

## 许可与免责声明

本项目基于 [MIT License](LICENSE) 开源。第三方依赖、行情数据与品牌标识遵循各自许可协议。

> **免责声明**：FiReT 所展示的行情、财务数据、新闻摘要及 AI 研究输出仅供学习与研究参考，不构成任何投资建议或交易依据。市场有风险，决策请独立审慎判断。
