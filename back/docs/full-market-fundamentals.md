# 全市场非 AI 详细基本面持续采集

已改造 `scripts/full_market_fundamentals.py`：从 PostgreSQL 获取所有活跃证券，沪深 A 股、北交所、港股按成交活跃度交替遍历；过滤已识别的 ETF、杠杆产品，不将基金冒充上市公司。

**启动（PowerShell，位于 back 目录）**：
```powershell
.\.venv\Scripts\python.exe -m scripts.full_market_fundamentals --continuous
```

**查询实时进度**：
```powershell
.\.venv\Scripts\python.exe -m scripts.full_market_fundamentals --status
```

**安全停止**（当前单次来源请求会完成，之后退出）：
```powershell
.\.venv\Scripts\python.exe -m scripts.full_market_fundamentals --stop
```

**覆盖核查**：
```powershell
.\.venv\Scripts\python.exe -m scripts.coverage_gaps
```

任务检查点：`back/var/full_market_fundamentals.sqlite3`；心跳：`back/var/full_market_fundamentals_status.json`；每项数据的结果和失败原因：`back/var/logs/full_market_YYYYMMDD.jsonl`；进程输出在 `full_market_daemon_*.out.log`、异常在 `*.err.log`。

- **无固定批次及股票数量上限**，运行至完整扫描后仍保留持续模式；成功任务 30 天后可刷新。
- **尊重源站限制**：单进程串行访问、每次外部请求至少间隔 3 秒、每类任务最多自动尝试 4 次、指数退避与长时间冷却；不能绕开数据源的频控或授权。
- 运行条件：用户电脑开机且数据库/网络可用，进程未被关闭或系统终止。Windows 进程不是云端托管服务；重启电脑后需再次执行启动脚本。
- 港股前十大股东/实控人来源尚未完成正式文件验证，本采集器不伪造，也不把港股通中央结算持仓当作股东名册。
- 已有数据库中 5,217 只沪深 A 股具有部分利润/现金流事实表，但不代表财务指标、股东、估值、公司资料完整；本采集器按类别补足。
- 财务新指标包括毛利率、净利率、资产负债率、营收/归母净利润增长率、每股净资产、ROA、ROIC 等，`20261106_0010` 迁移仅添加定义。源站未返回的字段保持为空。
- 原有行情事实表、K 线及 RSSHub 新闻不被此采集器清空或重建。日、周、月技术评级从数据库历史行情计算，无额外行情接口请求。

**状态解释**：`pending` 待采集、`done` 已写入本次类别的数据、`empty` 来源目前无有效数据、`retry` 暂时失败、`blocked` 重复失败进入长退避；应以数据库覆盖核查确认有效股票与完整字段，而不是把任务成功数当成每股完整基本面。首次遍历需要持续运行，不能声称启动就已完成全市场抓取。
