# 后端数据服务

FiReT 的 FastAPI 服务负责行情、财务、新闻、技术指标和 AI 研究接口。数据库使用 PostgreSQL，结构通过 Alembic 管理。

## 开发运行

在项目根目录按 [项目说明](../README.md) 安装依赖、配置 `back/.env` 并执行迁移。随后在 `back` 目录运行 `.venv/Scripts/python.exe main.py`。服务默认监听 `127.0.0.1:8000`。

## 常用接口

- `GET /health` 查看服务状态
- `GET /api/v1/market/overview?market=CN` 查询市场概览
- `GET /api/v1/stocks?market=CN&page=1&page_size=20` 查询股票
- `GET /api/v1/stocks/SSE:600036` 查询个股资料

## 数据与研究

行情、财务与新闻来源及采集口径见 [业务数据说明](docs/business-data-implementation.md)。AI 工具与技能约定见 [AI SDK 接入规范](../docs/AI%20SDK接入规范.md)。模型可在工作台设置页配置。

## 测试

在 `back` 目录运行 `.venv/Scripts/python.exe -m unittest discover -s tests`。
