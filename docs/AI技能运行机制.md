# FiReT AI 技能与研究代理运行机制

本文档说明 FiReT AI 研究助手的交互入口、多代理分工、内置研究技能、只读数据工具以及扩展规范。底层 SDK 工程约定参见 [AI SDK 接入规范](AI%20SDK接入规范.md)。

## 工作台入口与上下文

点击顶部导航栏「AI 助手」（或图表页右侧工具栏入口）可展开研究助手面板，支持**侧栏分栏**与**浮层**两种布局模式，并提供多会话历史管理、思考强度切换、附件上传与随时中止生成。

- **普通业务页**：自动携带当前页面路径、证券标识与可见页面文本摘要作为研究上下文；
- **图表工作台**：自动同步当前证券代码、K 线周期与当前可见区间价格柱数据。

## 专业研究代理分工

主助手既可直接调用数据工具，也可通过 `run_agent` 将子任务委派给 4 类专业代理。所有代理共享设置页模型配置，但仅被授予其职责范围内的只读工具：

| 代理标识 | 名称 | 核心职责 | 可用工具 |
| --- | --- | --- | --- |
| `equity` | 股票研究 | 研究公司业务、已披露财报、新闻事件与联网核实 | `company_financials`、`news_events`、`search_news`、`search_company_news`、`web_search`、`read_webpage`、`stock_quote`、`price_history` |
| `macro` | 市场研究 | 研究市场指数表现、跨市场变化与宏观事件 | `market_snapshot`、`stock_quote`、`price_history`、`news_events`、`search_news`、`web_search`、`read_webpage` |
| `quant` | 量化研究 | 基于历史价格序列与 TA-Lib 指标分析趋势、动量与波动 | `stock_quote`、`price_history`、`technical_indicators` |
| `risk` | 风险分析 | 结合持仓假设、止损位、波动幅度与基本面评估交易风险 | `stock_quote`、`price_history`、`technical_indicators`、`company_financials` |

## 内置研究技能

用户可在输入框菜单中手动指定技能，也可由主助手按需通过 `use_skill` 动态加载对应工作流。系统内置 12 项标准化研究技能：

| 技能标识 | 显示名称 | 归属代理 | 适用场景 |
| --- | --- | --- | --- |
| `market-overview` | 市场概览 | 市场研究 | 概述市场整体表现、领涨板块与主要驱动因素 |
| `week-ahead` | 下周预告 | 市场研究 | 整理下一交易周重点关注事项与关键价位 |
| `technical-analysis` | 技术分析 | 量化研究 | 分析趋势方向、关键支撑阻力位、动量与量价信号 |
| `market-trend` | 行情走势分析 | 量化研究 | 梳理阶段价格变化与量价配合关系 |
| `multi-timeframe` | 多时间段检查 | 量化研究 | 对比日线、周线与月线趋势的一致性与分歧 |
| `compare-symbols` | 比较标的 | 量化研究 | 按统一时间窗口与口径对比多只证券表现 |
| `watchlist-scan` | 监视列表扫描 | 量化研究 | 对用户提供的自选标的批量筛选技术形态 |
| `earnings-review` | 财报回顾 | 股票研究 | 核对财报关键指标、报告期、币种与披露时间 |
| `news-digest` | 新闻摘要 | 股票研究 | 归并指定标的的新闻主题并梳理影响路径 |
| `news-sentiment` | 新闻情绪分析 | 股票研究 | 结合原文证据判断新闻事件对目标公司的影响方向 |
| `trade-plan` | 交易计划 | 风险分析 | 围绕入场条件、止损失效位、目标与盈亏比整理计划 |
| `position-check` | 持仓检查 | 风险分析 | 基于用户入场价与止损位核查持仓风险与波动距离 |

## 研究工具清单

工具由后端只读研究模块 `app.modules.copilot_research` 提供，所有返回值保留原始来源与时间戳：

| 工具名称 | 功能说明 | 数据范围与口径 |
| --- | --- | --- |
| `search_instruments` | 按名称或代码检索证券 | 返回匹配的系统代码、名称与市场 |
| `stock_quote` | 查询证券报价 | 返回已发布的 15 分钟延迟报价及行情时间 |
| `price_history` | 查询历史价格序列 | 支持 `1D` / `1W` / `1M` 周期及 `5d` / `1mo` / `3mo` 区间，周月线由不复权日线聚合 |
| `technical_indicators` | 计算技术指标 | 基于 TA-Lib 计算均线、RSI、MACD、布林带、ATR、ADX、随机指标；预热不足返回空值 |
| `company_financials` | 查询财报与估值 | 返回已披露财报原值、报告期、币种、来源与最新估值 |
| `market_snapshot` | 查询市场指数快照 | 支持 `CN`、`HKEX` 或 `all`，返回延迟发布指数点位、涨跌幅与滞后标记 |
| `news_events` | 查询证券去重新闻事件 | 扫描指定证券关联新闻并按事件去重，附规则方向与原文摘录 |
| `search_news` | 按关键词检索站内新闻 | 支持多关键词匹配与可选证券过滤 |
| `web_search` | 搜索公开网页与新闻 | 通过已配置的 SearXNG 服务检索外部公开资料 |
| `read_webpage` | 提取网页正文 | 通过 Trafilatura 提取指定公开链接正文，仅作为外部证据 |
| `search_company_news` | 综合检索公司新闻 | 联合查询本地证券库与联网新闻并明确区分来源 |

## 技能目录与扩展规范

技能定义遵循 [Agent Skills](https://agentskills.io/specification) 结构，存放于 `back/app/modules/copilot_research/skills/<skill-name>/`：

- **`SKILL.md`**：YAML Frontmatter 声明 `name`、`description` 与 `metadata.agent`（指定归属代理），Markdown 正文定义标准分析步骤与输出要求；
- **`agents/openai.yaml`**（可选）：配置 `interface` 字段（展示名称、简介与默认提示词），供前端菜单展示。

代理与工具映射维护在 `back/app/modules/copilot_research/catalog.py`，工具查询实现位于同目录 `data.py`，SDK 工具绑定位于 `back/app/adapters/news_ai/research.mjs`。

## 致谢与许可

代理分工与技能组织设计参考 [TradingAgents](https://github.com/TauricResearch/TradingAgents)（Apache-2.0），技术指标计算使用 [TA-Lib Python](https://github.com/TA-Lib/ta-lib-python)，工具编排基于 [Vercel AI SDK](https://ai-sdk.dev/)。
