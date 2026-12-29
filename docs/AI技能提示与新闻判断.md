# AI 技能提示与新闻判断

## 界面提示

新会话按页面上下文展示默认问题。证券页侧重走势、新闻、财报和周期比较，市场页提供市场概览等问题。手动选择技能后展示该技能的默认问题和后续问题。回答完成后展示后续问题，优先使用已选技能，未选择时按上一条问题匹配技能。点击提示通过 assistant-ui 发送消息。提示来自预设配置，不额外请求模型生成。

前端使用 `ThreadPrimitiveSuggestions`、`SuggestionPrimitiveTrigger` 和 `SuggestionPrimitiveTitle`。技能菜单和输入框继续沿用现有组件。技能默认提示由后端技能接口提供，后续问题维护在 `back/app/modules/copilot_research/suggestions.yaml`。

## 技能结构与注入

每个技能目录包含 `SKILL.md` 和可选的 `agents/openai.yaml`。本项目还在技能前置元数据中用 `metadata.agent` 指定研究代理。该字段由 FiReT 解释。

| 文件或字段 | 用途 |
| --- | --- |
| `SKILL.md` 的 `name`、`description` | 名称、适用范围和触发条件 |
| `SKILL.md` 正文 | 被选中后提供工作流程、工具使用和输出要求 |
| `agents/openai.yaml` 的 `interface` | 可选的展示名称、简述和默认提示 |
| `suggestions.yaml` | FiReT 后续问题配置，不进入模型指令 |

Codex 使用渐进加载。起始目录可包含技能名称和描述，选中后读取正文。Codex CLI 的部分版本默认省略初始目录中的描述，具体以版本和配置为准。官方 `openai.yaml` 还支持调用策略和 MCP 依赖声明。FiReT 当前只读取其中的界面字段，工具权限由代理的工具列表决定。

本机的 `metric-diagnostics` 示例将工作流程写在 `SKILL.md`，并在 `agents/openai.yaml` 中配置界面名称、简述、默认提示和调用策略。该结构可供参考，具体业务步骤由各技能定义。

FiReT 在请求中提供技能目录。用户手动选中时，后端将正文加入本轮指令。主代理也可以通过 `use_skill` 加载流程，或通过 `run_agent` 委派给具备对应工具的代理。模型使用 Vercel AI SDK 执行工具调用。

## 新闻情绪判断

1. 确认报道与目标证券的关系，识别主体、披露时间和事件阶段。转载按事件合并。
2. 判断事实可能怎样影响公司收入、利润、现金流、风险或股东权益。核对事件规模与公司规模，存在可靠预期数据时再比较预期差。
3. 正面和负面表示对目标公司的方向性影响。中性表示暂时无法识别明确方向的事实。分歧表示存在相反的影响。待核实表示传闻、预案、否认或证据不足，需解释具体状态。
4. 规则标签用于发现线索，模型应核对原文证据。价格变化可以提供背景，单凭涨跌无法证明新闻造成了变化。
5. 汇总注明时间窗口和样本范围。研究工具目前扫描最多 200 篇关联报道，返回最多 10 个规则识别的去重事件。可用关键词搜索补查未覆盖主题。样本不能代表全部新闻。

输出先给结论和重要事件，再说明事实、影响路径、来源和发布时间。只有数据缺失或滞后影响结论时才说明其影响，避免逐项罗列缺口。

## 参考

- [TradingView 图表](https://cn.tradingview.com/chart/KoJmz1Gx/) 的 AI Copilot 入口展示图表方向、关键价位、交易计划和标的动态等起始提示。部分提示在本次访问中不可用。
- [assistant-ui Vue Suggestions](https://www.assistant-ui.com/docs/vue/suggestions) 提供静态建议及生成式后续建议。当前使用静态配置。
- [Codex 技能文档](https://learn.chatgpt.com/docs/build-skills) 和 [skill-creator](https://github.com/openai/skills/blob/main/skills/.system/skill-creator/SKILL.md) 说明技能目录、渐进加载和可选界面配置。
- [TradingAgents 使用文档](https://github.com/TauricResearch/TradingAgents/blob/main/docs/usage.md) 将代理分为股票、宏观、量化和风险研究，并按需加载技能。FiReT 保留现有数据工具和代理分工。
- [OpenAI Public Equity Investing](https://github.com/openai/plugins/blob/main/plugins/public-equity-investing/skills/public-equity-investing/SKILL.md) 提供财报、事件驱动、风险和估值等细分流程。其事件分析强调概率、时点、收益与下行风险。
- [Anthropic Financial Services](https://github.com/anthropics/financial-services) 提供股票研究、财报复核等工作流。部分数据连接依赖外部服务，FiReT 使用已有业务数据。
- [finance-skills](https://github.com/kangcodex/finance-skills) 提供市场监测和新闻订阅技能，适合参考来源与流程组织。
