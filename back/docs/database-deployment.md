# PostgreSQL 数据库部署

## 全新部署

使用 PostgreSQL 17。建表脚本 [schema.sql](schema.sql) 对应迁移版本 `20261202_0026`，包含 49 张表、主外键、索引、中文注释和必要的财务指标及行业分类字典。脚本会写入 Alembic 版本记录，不包含行情、新闻或其他采集业务数据。

在项目根目录使用 PowerShell 执行以下命令。数据库账号和名称请替换为实际配置，命令会按客户端配置提示输入密码。

```powershell
# 创建全新空数据库。
createdb -h 127.0.0.1 -U postgres firet

# 导入结构和初始化字典，遇到错误立即停止。
psql -h 127.0.0.1 -U postgres -d firet -v ON_ERROR_STOP=1 -f back/docs/schema.sql

# 核对迁移版本。
psql -h 127.0.0.1 -U postgres -d firet -c "SELECT version_num FROM alembic_version;"
```

在 `back/.env` 中设置 `DATABASE_URL`，指向刚创建的数据库。请勿提交账号密码。随后按 [后端说明](../README.md) 配置 Python 环境并启动采集任务，逐步写入业务数据。

## 已有数据库

先备份并核对当前迁移版本。已有业务库不要直接导入建表脚本。升级时在 `back` 目录执行 `python -m alembic upgrade head`，并先在备份副本验证升级。

## 验证说明

脚本已在隔离的 PostgreSQL 17.11 空库中导入，并验证表清单和迁移版本。当前历史迁移使用了随代码变化的模型定义，直接从零执行全部历史迁移可能遇到重复索引或字段。全新部署请先导入本脚本。
