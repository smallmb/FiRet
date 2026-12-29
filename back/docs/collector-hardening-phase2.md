# 采集系统生产化重构：阶段二

基于 b29b616，新增可恢复的 PostgreSQL 基本面任务队列、公共 Worker 执行边界、进程内数据源治理、只读运行指标。旧 SQLite 启动方式保持兼容；本阶段尚未切换生产运行进程。

## 新增接口和组件
- app/collectors/task_queue.py：原子领取、租约令牌、续期、过期回收、带抖动的退避、死信、定期刷新与幂等导入。
- app/collectors/source_gate.py：每个基本面源接口的熔断、半开试探和进程内最小请求间隔。
- app/collectors/monitoring.py、app/api/collector_routes.py：GET /api/v1/collectors/health?hours=24（1–168 小时），汇总历史采集记录及 PostgreSQL 队列状态。并非进程实时存活检测。
- scripts/run_fundamentals_queue.py：显式启用 PostgreSQL 队列，沿用现有业务采集和本机互斥锁。
- migrations/versions/20261124_0013_collector_tasks.py：仅新增任务表及索引，不修改原有业务表。

## 迁移与切换顺序（尚未执行）
1. 停止旧基本面 worker，确认其已经退出；保留原 SQLite 文件及其 WAL，做一致性备份。不要同时运行两种队列。
2. 从 back 目录运行 .venv\Scripts\python.exe -m alembic upgrade head。
3. .venv\Scripts\python.exe -m scripts.run_fundamentals_queue --import-legacy
4. .venv\Scripts\python.exe -m scripts.run_fundamentals_queue --seed
5. .venv\Scripts\python.exe -m scripts.run_fundamentals_queue --status
6. 检查任务数量及状态后，用 --once 进行一个真实任务冒烟测试，再决定 --continuous。通过原 --stop 命令申请停止，等待当前任务结束。
7. 死信任务恢复需要明确 --requeue-dead --symbol 或 --kind，避免无界重试。不要在未经核对时批量重新采集。
8. 如需回退，停止新 worker 后切回旧入口；新队列执行的进度不会自动反向同步至 SQLite，应先核对业务数据覆盖与任务状态。不建议直接删除新队列表。

## 验证
80 项测试全部通过，其中本轮新增 13 项；PostgreSQL 队列与财务 upsert 使用事务内临时表验证，测试结束回滚。Alembic 新版本 SQL 离线生成成功；尚未执行实际生产迁移、历史 SQLite 导入、真实上游压力测试或长期运行测试。

## 后续
- 将行情与新闻任务逐步迁移到持久化调度控制面，统一跨进程源配额。
- 增加报价时点防回退、新闻跨源唯一约束、异常数据隔离和数据对账。
- 增加任务运行历史、实时心跳和告警、依赖锁定、CI、服务守护。
- 当前任务租约保护任务状态，业务写入仍依赖幂等；不承诺 exactly-once。
