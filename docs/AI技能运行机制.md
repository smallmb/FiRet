# FiReT AI 技能运行机制

开发约定见 [AI SDK 接入规范](AI%20SDK接入规范.md)。

## 运行方式

现有 AI 侧栏使用 Vercel AI SDK。用户选择技能后，服务端加载对应的 `SKILL.md` 工作流程。未选择时，主助手可通过 `use_skill` 加载流程。主助手可直接使用数据工具，也可通过 `run_agent` 将独立任务交给股票研究、市场研究、量化研究或风险分析代理。代理共享设置页的模型，各自只获得职责范围内的工具。

工具调用和结果由 assistant-ui 展示，并随会话保存。一次主研究最多 8 个模型步骤，代理最多 5 个。调用模型可能产生费用。模型服务需支持 OpenAI 兼容工具调用。

## 数据与指标

| 工具 | 数据 |
| --- | --- |
| `price_history` | 已落库的日线、周线、月线，最近价格及区间高低点 |
| `technical_indicators` | TA-Lib 均线、RSI、MACD、布林带、ATR、ADX、随机指标 |
| `news_events` | 近 30 天证券关联新闻，复用现有事件合并与规则方向 |
| `company_financials` | 已披露财报原值、报告期、币种、来源和最近估值 |
| `market_snapshot` | 大陆和香港指数最近保存的报价及时间 |

行情采用已保存的不复权日线，周月线由日线聚合。无对应历史时可使用同周期图表快照。指标预热不足时返回空值。自选扫描需要用户提供代码。当前未接入一致预期、未来经济日历、四小时历史和图表绘图工具，相关技能应说明数据缺项。

## 扩展与来源

技能放在 `back/app/modules/copilot_research/skills/<名称>/SKILL.md`，采用 [Agent Skills](https://agentskills.io/specification) 的 YAML 头和 Markdown 正文。代理职责和工具列表位于同目录上级的 `catalog.py`。工具读取位于 `data.py`，AI SDK 执行位于 `back/app/adapters/news_ai/research.mjs`。

设计参考 TradingAgents 1.0.4 的 `src/engine/delegation.ts`、`src/agents/catalog.ts` 和 `specs/agents`、`specs/skills`。上游采用 Apache-2.0，许可见 [TradingAgents 上游仓库](https://github.com/TauricResearch/TradingAgents)。本项目按现有业务数据实现适配。技术指标使用 [TA-Lib Python](https://github.com/TA-Lib/ta-lib-python)，工具循环使用 [AI SDK](https://ai-sdk.dev/docs/ai-sdk-core/tools-and-tool-calling)。
