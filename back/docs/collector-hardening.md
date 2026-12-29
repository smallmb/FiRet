# 采集系统生产化重构：阶段一

基线：ca51c6b。目标：在不改变前端 API、数据库表结构和股票 15 分钟延迟策略的前提下，修复数据质量、采集窗口、并发与资源释放问题。

## 已实施
- app/core/collector_lock.py：统一 PostgreSQL advisory lock，显式解锁，释放异常时使连接失效。
- app/core/trading_session.py：根据交易日历与结算等待期确定最近已完成日线交易日。
- app/integrations/akshare/client.py：进程级并发上限、流式输出限制、取消与超时清理。
- app/jobs/intraday_sync.py：延迟窗口、关注证券轮询。
- app/jobs/market_sync.py、history_backfill.py：日线边界、采集结果状态区分。
- app/jobs/news_sync.py：本地 RSSHub URL 校验、流式响应限额、采集互斥与退出码。
- app/repositories/market_repository.py：拒绝非法价格、非有限数字、负成交量；按业务主键去重。
- scripts/sync_market_data.py：调度入口互斥、跨任务全量同步互斥。
- tests/test_collector_hardening.py：新增 15 项单元与模拟子进程回归测试。

## 第二阶段目标（尚未实施）

架构：Scheduler → Durable Task Queue → Collector Worker → Source Adapter → Data Validator → Repository → PostgreSQL → API。另设任务运行记录、源健康状态、覆盖率和告警模块。前端继续通过既有 REST/SSE 接口读取数据，不直接触发外部源调用。

1. 持久化任务队列：任务唯一键、租约、心跳、重试次数、next_run_at、失败死信；使用 PostgreSQL 实现，无需立即引入额外中间件。
2. 数据源治理：统一源适配器和源级限流、指数退避、熔断、超时预算、可用性统计；历史补全与前台关注证券分设优先级和资源预算。
3. 数据质量治理：区分 NULL 与真实 0，补充币种、复权、成交量单位、源时间、采集时间和质量标记；将异常数据隔离而非静默修补。增加陈旧报价覆盖保护、收盘全量对账和新闻跨源数据库唯一约束。
4. 基本面回填：将本地 SQLite 任务状态逐步迁移到共享任务队列，保留断点，避免整库重抓；根据交易日及报告披露日期确定更新频率。
5. 可观测性：按任务和数据源记录耗时、吞吐、成功率、覆盖率、队列积压、延迟、最后成功时间；暴露只读采集健康 API。
6. 工程规范：固定依赖版本、CI、测试隔离、进程守护、滚动更新、故障注入与容量验证。

## 验收与发布
本阶段已通过 Python compileall 及 unittest discover 共 67 项测试（含原 52 项与新增 15 项）。现有回归测试包含本机数据库只读接口检查；尚未完成真实上游压力测试、长时运行测试、生产进程替换。发布时先在测试环境进行定时采集和收盘对账，再切换单个采集进程；保留基线版本回滚。不删除已有数据库数据，不强制重建表。