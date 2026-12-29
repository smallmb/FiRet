# FiReT 架构重构约定
## 核心原则
模块化单体：一个 FastAPI 应用、一个 PostgreSQL，独立采集角色。外部适配按变化来源分离，内部按业务责任聚合，不强制套用四层模板。写代码前回答：谁拥有这条业务规则和数据？为什么变化？谁依赖谁？
## 目标结构
- app/entrypoints/: HTTP、CLI、worker 入口和组装。
- app/adapters/: akshare/, tencent/, sina/, fuyao/, rsshub/, tradingview/。外部请求、鉴权、协议转换、来源字段标准化，不直接写业务表。
- app/modules/instruments/: 证券主数据、上市信息、Logo。
- app/modules/quotes/: 股票及指数行情、日线、分时、延时快照、历史导入、交易时段。
- app/modules/fundamentals/: 公司资料、财务报表、估值、分红、股东。
- app/modules/classification/: 行业、概念、成分股及来源体系映射。
- app/modules/news/: 最新新闻、历史新闻、公告、去重、关联证据。
- app/modules/market_analysis/: 排行、板块统计、市场广度、热图、样本覆盖。
- app/modules/technical/: 技术指标、评级。
- app/modules/macro/: 宏观指标定义、周期、观测。
- app/modules/data_sources/: 数据源配置、权限能力、进度、来源优先级。
- app/platform/: PostgreSQL session、通用任务队列、锁、调度、限流、日志、本机凭证存储。
- migrations/、tests/、infra/ 保留独立职责。
## 依赖规则
入口组装适配器和业务用例。业务模块拥有规则及数据写入，依赖必要的外部能力协议、其他模块公开接口和平台基础能力。适配器依赖协议及标准 DTO，不引用 API 路由或业务数据库实现。平台不包含业务规则。简单功能用函数，不复制固定 domain/service/repository/controller 目录；只有出现真正不同实现时才引入协议或抽象。禁止万能 utils/shared。
## 实际问题与迁移顺序
2026-11-25 AST 扫描确认 app/repositories/delayed_snapshot_repository.py:20 反向导入 app.api.market_routes。先将收盘选择及延时规则归入 quotes，API 和采集器复用。
1. 审查现有未提交变更，记录测试、数据库结构、任务状态和 API 契约。
2. news 试点：适配器只取数据，内部清洗、去重、关联和写入由 news 负责。
3. quotes 与 market_analysis：行情、历史导入、快照与排名统计分开；保证十五分钟发布边界。
4. fundamentals、classification、instruments、technical、macro：同花顺和 AKShare 共用业务写入入口，保留来源和口径。将 collectors/fuyao/collector.py 中跨业务入库拆开。models/analytics_layers.py 和 market_layers.py 逐步分拆，ORM 类唯一，保留兼容导出与迁移链。
5. data_sources、platform、entrypoints：收敛调度及启动入口，保留独立进程角色和任务状态。jobs/ 旧入口确认无引用后再删除。
6. 前端按 market/stocks/news/settings 聚合请求、类型和视图；保留现有 Vue/iframe 路由和静态资源兼容，逐步迁移。
每步独立提交及验收。不得改表名、重置数据库、覆盖未提交工作或丢弃任务断点和加密凭证。当前十年行情导入已完成，其余历史采集运行中；本次只固化方案，不搬迁模块、不重启进程。

## 2026-11-25 实施记录
已完成实际迁移：64 个后端实现文件迁至 adapters/modules/platform/entrypoints；原 import/CLI 兼容入口转发同一实现。ORM 58 个命名定义及六个单归属文件迁移到业务所有者，55 张表的 PostgreSQL DDL 和索引编译前后完全一致，数据库版本保持 0023。行情标准化和证券代码规则脱离 HTTP；收盘截面选择由 quotes 拥有；RSSHub HTTP 与新闻规范化分离；TradingView 分类请求解析脱离数据库；同花顺行情、年报、行业写入归各自业务入口，队列和原始观测归 data_sources。九个采集角色以 entrypoints.workers 启动，保留旧进程识别；历史文件完成标记减少启动重复扫描。Vue 市场/股票/设置 API 和类型归模块，公共请求归 platform，原复刻 HTML/JS 路由不搬迁。新增测试防止反向 HTTP 依赖、适配器写业务表、平台依赖业务、兼容路径产生重复实现。
剩余细化：模块中的既有采集用例仍直接使用 AKShare/RSSHub 等具体适配器，暂不强制加协议；大型业务路由内部的读模型、旧采集兼容层和静态 iframe 页面需渐进清理；不得误删仍被历史迁移、脚本或测试使用的兼容入口。项目根 AGENTS.md 记录长期开发原则。
