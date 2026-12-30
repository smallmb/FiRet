# Docker 部署指南

FiReT 提供基于 Docker Compose 的全栈容器化部署方案，包含 PostgreSQL 17、FastAPI 后端（内置 Python 3.12、TA-Lib 与 Node.js 22 AI SDK 桥接）、Nginx 静态前端与反向代理，以及按需启用的后台采集器（`collectors`）与自托管 SearXNG 联网搜索（`search`）服务。

## 服务拓扑

| 服务 | Profile | 基础镜像 / 构建文件 | 容器端口 | 宿主机暴露 | 持久化卷 |
| --- | --- | --- | --- | --- | --- |
| `postgres` | 默认 | `postgres:17-alpine` | `5432` | 仅容器内网 | `firet_pgdata`（首次空库自动导入 `back/docs/schema.sql`） |
| `backend` | 默认 | `back/Dockerfile` | `8000` | 仅容器内网 | `firet_backend_var`（挂载至 `/app/var`） |
| `frontend` | 默认 | `stock-analysis-web/Dockerfile` | `80` | `${FIRET_WEB_PORT:-8080}:80` | 无 |
| `collectors` | `collectors` | 复用 `backend` 镜像 | — | 无 | 共享 `firet_backend_var`（`/app/var`） |
| `searxng` | `search` | `searxng/searxng:latest` | `8080` | 仅容器内网 | 只读挂载 `infra/docker/searxng/settings.yml` |

前端 Nginx 负责托管 Vue 单页应用，并将 `/api/` 请求反向代理至 `backend:8000`。其中分时推送（`/api/v1/market/intraday/stream`）与 AI 研究助手（`/api/v1/assistant`、`/api/v1/chart/copilot`）已单独配置关闭代理缓冲、禁用流式压缩、300 秒读取超时及 20 MB 请求体上限（覆盖 16 MB 附件解析需求）。

## 环境要求

- Docker Engine 24 及以上版本
- Docker Compose v2 及以上版本
- 首次构建建议预留至少 4 GB 可用磁盘空间与稳定网络（用于拉取基础镜像、编译 TA-Lib C 0.6.4 并安装 Python 与 Node.js 依赖）

## 快速启动

1. 在项目根目录复制环境模板并设置安全凭据：

   ```bash
   cp .env.docker.example .env
   ```

   编辑 `.env`，替换以下三项敏感配置：
   - `POSTGRES_PASSWORD`：数据库密码；
   - `FIRET_MASTER_KEY`：模型 API Key 加密主密钥（可用 `openssl rand -base64 32` 生成；留空时后端会在持久化卷 `/app/var/secrets/.master.key` 中自动生成 `0600` 权限的本机密钥文件）；
   - `SEARXNG_SECRET`：启用联网搜索时的会话密钥（可用 `openssl rand -hex 32` 生成）。

2. 构建并启动核心服务（PostgreSQL + 后端 API + 前端 Web）：

   ```bash
   docker compose up -d --build
   ```

   首次启动时，`postgres` 容器会在空数据卷中自动执行 `back/docs/schema.sql`，完成 49 张业务表、索引、初始化字典与 `alembic_version` 版本记录创建。

3. 检查服务健康状态：

   ```bash
   docker compose ps
   curl -fsS http://localhost:8080/nginx-health
   curl -fsS http://localhost:8080/api/v1/health
   ```

4. 浏览器访问 `http://localhost:8080`，在「设置 → 模型配置」中填写 OpenAI 兼容模型地址、API Key 与模型名称并保存。

## 可选服务（Compose Profiles）

### 后台数据采集（`collectors`）

默认核心栈保持只读 API 运行；如需持续采集 A 股与港股行情、基本面、技术评级、行业分类与新闻快讯，启用 `collectors` Profile：

```bash
docker compose --profile collectors up -d
```

容器内由 `/app/run-collectors.sh` 统一拉起并监管以下 7 个独立采集角色，并在收到 `SIGTERM` / `SIGINT` 时优雅转发停止信号：

- `stock`、`index`、`delayed`：股票与指数日线/分时调度及延时快照；
- `industry`：市场广度、行业分类、指数成分股与宏观指标；
- `news`：财经新闻与快讯增量采集；
- `company`、`technical`：公司基本面与技术指标持续队列消费。

可通过 `.env` 中的 `FIRET_COLLECTORS` 按需裁剪启用的角色子集（例如仅保留 `stock,index,delayed,news`）。

### 自托管联网搜索（`search`）

启用内置 SearXNG 实例以支持 AI 研究助手联网检索与新闻核实：

```bash
docker compose --profile search up -d
```

启动后打开「设置 → 联网搜索」，填写容器内网地址 `http://searxng:8080`，点击「测试连接」并保存即可。`infra/docker/searxng/settings.yml` 已启用 `html` 与 `json` 输出格式，且不向宿主机暴露端口。

### 一键启动全部服务

```bash
docker compose --profile collectors --profile search up -d --build
```

## 关键环境变量

| 变量名 | 默认值 | 说明 |
| --- | --- | --- |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | `firet` / `firet` / `firet_change_me` | PostgreSQL 库名、账号与密码，自动拼接为后端 `DATABASE_URL` |
| `FIRET_WEB_PORT` | `8080` | 前端 Nginx 映射至宿主机的访问端口 |
| `FIRET_ALLOWED_ORIGINS` | `http://localhost:8080,http://127.0.0.1:8080` | 允许写操作与 AI 对话的浏览器 `Origin` 白名单，逗号分隔 |
| `FIRET_ALLOW_PRIVATE_NETWORK` | `1` | 允许来自 Docker 内网代理的请求通过来源守卫 |
| `FIRET_MASTER_KEY` | 空 | Linux 容器内加密存储模型 API Key 的主密钥；留空时自动生成 `/app/var/secrets/.master.key`（`0600`），生产环境建议显式配置并独立备份 |
| `FIRET_ALLOW_LOCAL_LLM` | `0` | 设为 `1` 时允许模型配置指向内网或宿主机本地 LLM 服务 |
| `FIRET_COPILOT_MAX_CONCURRENCY` | `4` | AI 助手同时运行的最大子进程数 |
| `FIRET_COLLECTORS` | `stock,index,delayed,industry,news,company,technical` | `collectors` 容器内启用的后台采集角色列表 |
| `SEARXNG_SECRET` | 示例占位值 | SearXNG 加密密钥，启用 `search` Profile 时务必替换为随机值 |

受限网络下构建镜像时，可在 `.env` 中配置 `PIP_INDEX_URL`、`NPM_REGISTRY` 与 `TALIB_SRC_URL` 以使用国内镜像源。

## 数据持久化、升级与备份

### 持久化卷说明

- `firet_pgdata`：PostgreSQL 全部业务数据表。
- `firet_backend_var`：挂载至 `/app/var`，保存加密后的模型配置、联网搜索配置（`web-search.json`）、AI 助手会话记录（`copilot.sqlite3`）及采集器运行状态。

> [!WARNING]
> 执行 `docker compose down -v` 会删除所有命名数据卷并清空数据库与配置。常规重启或升级请使用 `docker compose down` 或 `docker compose up -d --build`。

### 数据库升级与备份

已有业务库在版本升级时通过 Alembic 增量迁移，切勿重新导入 `schema.sql`：

```bash
# 升级前备份数据库
docker compose exec -T postgres pg_dump -U "${POSTGRES_USER:-firet}" -Fc "${POSTGRES_DB:-firet}" > firet-backup.dump

# 执行增量迁移
docker compose exec backend alembic upgrade head
```

如需从备份恢复至空库：

```bash
docker compose exec -T postgres pg_restore -U "${POSTGRES_USER:-firet}" -d "${POSTGRES_DB:-firet}" --clean --if-exists < firet-backup.dump
```

## 生产与公网部署建议

1. **配置访问域名与白名单**：通过反向代理（如 Nginx、Caddy 或 Traefik）对外提供 HTTPS 访问时，必须将实际访问域名加入 `.env` 的 `FIRET_ALLOWED_ORIGINS`（例如 `https://firet.example.com`），并在外层代理中关闭 `/api/v1/market/intraday/stream`、`/api/v1/assistant` 与 `/api/v1/chart/copilot` 的响应缓冲。
2. **妥善保管主密钥**：将 `FIRET_MASTER_KEY` 独立备份于密钥管理器或安全配置中；主密钥变更后需在设置页重新保存模型 API Key。
3. **接入本机或局域网 LLM**：若容器内后端需要访问宿主机运行的 Ollama 或 vLLM，设置 `FIRET_ALLOW_LOCAL_LLM=1`，并在 `docker-compose.override.yml` 中为 `backend` 添加 `extra_hosts: ["host.docker.internal:host-gateway"]`。
4. **与本地开发共存**：本方案不影响现有本地开发脚本及 `infra/compose.yaml`（默认将开发库映射至 `127.0.0.1:5432`）。全栈部署中的 `postgres` 不占用宿主机 `5432` 端口，可与本地开发环境安全隔离。
