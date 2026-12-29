# 图表 AI 助手

## 使用

点击页头的 AI 助手按钮，即可在当前页面右侧打开侧栏。图表页也可使用右侧工具栏的星形图标，并切换分栏和浮层。可创建对话、查看当前会话内的历史、发送问题和停止生成。刷新页面后对话历史会清空。

聊天使用设置页保存的 OpenAI 兼容模型。普通页面发送路径和最多 12000 字符的页面文字，图表页发送当前证券、周期和最多 60 根可见价格柱。模型根据提供的资料分析，暂未接入新闻检索、交易执行或多代理辩论。

## 实现

- 前端使用 [assistant-ui Vue](https://www.assistant-ui.com/docs/vue/installation) 的消息、输入和会话组件，以及 AI SDK 聊天运行时。样式沿用 FiReT 图表主题。
- FastAPI 从现有模型设置读取凭据，调用已有 Node AI SDK 依赖。凭据留在服务端，模型回复通过 AI SDK 消息流返回。
- 图表数据随每次提问更新。周线和月线使用当前图表聚合后的价格柱，回放时仅发送已显示的区间。

## 开源项目调研

本地参考源码位于 `references/sources`，版本以本次检出的提交为准。

| 项目 | 本地版本 | 底层实现 |
| --- | --- | --- |
| [TradingAgents](https://github.com/TauricResearch/TradingAgents) | 1.0.4，`d25ed95` | TypeScript、Node.js、Vercel AI SDK。主代理调用数据和计算工具，按需委派股票研究、宏观、量化和风险代理。模型适配位于 `src/models`，执行和委派位于 `src/engine` 与 `src/agents`。 |
| [TradingAgents-CN](https://github.com/hsliuping/TradingAgents-CN) | `7f7afac` | Python，依赖 LangGraph 和 LangChain。应用层使用 FastAPI、Vue、MongoDB、Redis。其核心与应用层许可证不同，复用前须核对授权。 |

FiReT 当前采用已有的 AI SDK 和模型设置，先完成只读图表分析。后续如需多代理研究，可借鉴 TradingAgents 的工具和委派结构，按 FiReT 的行情与新闻模块提供数据。

## 验证

运行前端 `npm run build`，在 `back` 目录运行 `.venv/Scripts/python.exe -m unittest discover -s tests -p test_chart_copilot.py -v`。测试使用本地模拟模型，覆盖标准流、上下文和来源校验，不会调用已保存的外部模型。
