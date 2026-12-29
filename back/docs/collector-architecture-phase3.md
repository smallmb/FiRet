# FiReT 采集领域划分与前后端目录治理（第三阶段）

## 独立执行职责

四类数据采集 + 一类内部计算。统一 PostgreSQL、连接层、外部适配器和日志规范；独立角色锁和执行入口。避免把股票、指数、财报、新闻和指标计算放在同一个长任务中。

| 角色 | 模块 | 任务 |
| --- | --- | --- |
| stock | app.collectors.stock.collector | 股票分时固定延迟、收盘后快照、近期日线补齐、历史回填、广度/社区/图标 |
| index | app.collectors.index.collector | 指数报价、已支持指数分时、指数日线与历史回填 |
| company | app.collectors.company.collector | 公司资料、财报、估值、股东、上市资料及分红 |
| news | app.collectors.news.collector | RSSHub 来源级调度，清洗、链接去重、证券关系写入 |
| technical | app.collectors.technical.collector | 读取已存日 K，计算日周月年指标及评级，不请求行情源 |

股票和指数共用 market/scheduler.py、sync.py、intraday.py、history.py、watch.py，按 scope 严格路由。company 和 technical 共用 collectors/queue_worker.py 与 task_queue.py，按互斥的 kind 集合领取任务。旧 SQLite 实现保留在 company/legacy_worker.py，旧 jobs 和 scripts CLI 保留兼容别名。market_data.py 的实现迁至 app/api/market_routes.py；旧导入仍兼容，后续可把其中的标准化函数进一步抽取。

公司数据的更新策略：估值默认每日，财报/资产负债/分红默认每七日，静态公司资料默认三十日。技术指标每天刷新，历史不足时一天后重试。基础行情不通过技术指标 worker 获取，市场广度仍由股票角色处理，因为现有计算依赖一次收盘后外部截面。后续可将截面采集与广度计算进一步拆为独立流水线。

新闻源配置：app/collectors/news/sources.py。每源独立十五分钟调度，启动分批错开，最多两个并行线程；写入事务使用 advisory xact lock 防止本采集器内跨源重复插入。同一文章证券关联限制十二个不同证券；尚无数据库级全局唯一约束。

股票日线补齐：stock/eod.py。近期日线缺口和向过去延伸的历史回填是不同任务。最新交易日补齐每两分钟检查一轮、每市场最多四只，单轮并行最多两只。它不是全市场每日完整覆盖承诺，需要根据实际吞吐、源配额和缺口数量做容量规划。

## 目录归属

- back/app/collectors/{stock,index,company,news,technical}：各角色入口及业务实现。
- back/app/collectors/market：股票和指数共享引擎。
- back/app/collectors/{roles,queue_worker,task_queue,source_gate,monitoring}.py：控制面与公共治理。
- back/app/api：路由；services：纯计算和业务服务；models：ORM；repositories：持久化；integrations：数据源适配；core：公共基础设施。
- stock-analysis-web/src/services/{core,market,stocks,collectors}：原生 Vue 请求层，index.ts 公共出口。
- stock-analysis-web/src/legacy：iframe 静态页面宿主。
- stock-analysis-web/public/static/js/{api,market,stock,news,charts,shared}：浏览器业务脚本。
- stock-analysis-web/public/{markets,symbols,news,news-flow}：保留现有页面 URL；不改 UI。
- infra/start-collectors.ps1：独立角色启动配置。-Plan 仅展示计划，不启动进程。
- migrations、tests、docs 分别负责数据库迁移、测试、说明。运行日志、SQLite、缓存、.env、虚拟环境不进 Git。

## 切换步骤（本轮未执行）

先备份并确认原合并采集器、旧基本面 worker、旧新闻调度器停止。不要与原入口同时运行。
在 back 目录使用 .venv\Scripts\python.exe：

1. -m alembic upgrade head
2. -m app.collectors.company.collector --import-legacy（导入旧 SQLite，含历史 technical 任务；如果旧状态不存在则先核查业务覆盖后直接 seed）
3. -m app.collectors.company.collector --seed
4. -m app.collectors.technical.collector --seed
5. 分别用 --status 查看队列，--once 执行单任务冒烟验证。
6. 股票/指数/新闻：各角色模块 --schedule；公司/技术：各角色模块 --continuous。
7. 从项目根目录运行 infra/start-collectors.ps1；可传 -Roles stock,index,news 或 -Roles company,technical。启动脚本只检查队列表是否存在，不替代迁移、导入及验收。
8. 公司/技术分别使用对应模块 --stop，待当前任务完成后退出。股票、指数、新闻由各自进程管理器停止。

启动后须核查采集日志、延迟策略和数据覆盖率。当前旧 start_all.bat 仍保留旧合并行情入口，新五角色入口显式启用。不要将两种启动方式混用。FastAPI 请求只读业务数据，SSE 通过关注登记协调采集，而非直接向行情源请求。

## 验证范围

后端 88 项测试通过，新增 8 项职责路由、临时 PostgreSQL 任务隔离、RSI 边界、数据读取复用和兼容导入测试；五个模块 --help 正常退出。前端 182 条路由、184 个 HTML 静态资源检查通过，3 项单元测试及 TypeScript/Vite 正式构建通过。未执行生产迁移或导入，不声称真实上游容量验证、所有证券的每日全量覆盖、进程自动守护或跨进程全局限流已完成。
