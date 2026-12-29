# FiReT AI SDK 接入规范

## 适用范围

后端通过现有 `back/app/adapters/news_ai` 使用 Vercel AI SDK 7 和 OpenAI 兼容适配器。模型地址、密钥和模型由设置页管理。研究规则、证券查询和新闻口径归各业务模块所有，SDK 负责模型调用、工具循环和消息流。

## 工具与代理

1. 用 SDK 的 `tool({ description, inputSchema, execute })` 定义工具。输入使用项目已有的 Zod，执行函数调用对应业务模块。说明写清数据范围、时间和单位。服务端凭据留在服务端。
2. `streamText` 用于现有侧栏的流式回答。需要多步骤时使用 `stopWhen: isStepCount(n)`，根据业务设置次数。SDK 执行带 `execute` 的工具，并将结果交回模型继续生成。
3. 可复用的专业代理使用 `ToolLoopAgent`，通过 `instructions`、`tools` 和 `stopWhen` 定义职责。主助手可用 `tool` 包装代理，在 `execute` 中调用代理的 `generate`。只传任务所需上下文，避免整个会话重复进入子代理。
4. 将 SDK 执行参数中的 `abortSignal` 传给子代理和可取消的数据请求。主助手最多 8 步，每次专业代理最多 5 步，最后一步关闭工具调用并整理结论。整轮生成不再设置固定的 180 秒超时，用户仍可停止生成。两个步数上限分别计数。
5. 技能沿用项目的 `SKILL.md` 文件和 `use_skill` 工具。技能是研究流程，代理负责模型和工具调用。新增技能时复用已有数据工具，按实际需要增加工具。

## 消息与会话

- 使用 SDK 的 UI 消息流，前端沿用 assistant-ui Vue。工具消息按调用编号展示输入、结果和错误。
- 当前 FastAPI 从 SDK 流增量保存文本和已获得的工具输入、输出，刷新后恢复显示。后续发给模型的历史目前只包含文本和附件，工具结果不会自动作为历史证据重放。
- assistant-ui 的历史适配器通过 `withFormat` 恢复消息，并将 SDK 删除操作发送到会话消息接口。重复删除已不存在的消息返回成功。流式消息由后端保存，适配器不重复写入。
- 重新生成使用 SDK 的 `reload` 和 `regenerate-message` 请求。后端保留对应问题，替换其后的旧分支，再保存新的流式回复。
- 新增消息类型时同步检查保存、恢复和模型输入。SDK 提供 `validateUIMessages` 供持久化消息校验。现有跨语言存储链路尚未接入该校验，扩展消息结构时应一并评估接入。
- 需要实时显示子代理内部步骤时，可进一步接入 SDK 的子代理流式方案。当前展示委派状态和最终报告，内部步骤不单独推送。
- 新会话使用静态入口提示。回复后的问题由 assistant-ui 的 `createSuggestionAdapter` 根据最近对话生成，经后端复用当前模型配置，再由 `ThreadPrimitiveSuggestions` 展示。生成失败时不显示固定替代问题。
- 附件每轮最多 3 个，单个不超过 3 MB。支持 DOCX、XLSX、XLS、PPTX、RTF、PDF、PNG、JPEG、WebP 和常见文本文件。办公文档在后端提取文字、表格和工作表内容，提取结果最多 12 万字。原文件保留在会话中。XLSX 公式以公式文本传入，不在服务端计算。图片和 PDF 的模型识别能力取决于所选服务商。

## 当前接入情况

| 模块 | 实现 |
| --- | --- |
| 研究助手 | `chart.mjs` 使用 `streamText`、`isStepCount` 和 UI 消息流 |
| 数据工具 | `research.mjs` 使用 `tool`、Zod 和服务端只读查询 |
| 专业代理 | `ToolLoopAgent` 按职责加载工具，由 `run_agent` 委派 |
| 新闻分析 | `index.mjs` 使用 `generateText`、`Output.object` 和 `embedMany`，沿用新闻业务核验 |
| 会话标题 | `title.mjs` 使用 `generateText` |

OpenAI 兼容地址可连接不代表该模型支持工具调用、结构化输出或向量接口。使用本地模拟服务验证 SDK 链路，接入新模型时再单独测试服务商能力。

## 官方文档

- [工具调用与多步骤](https://ai-sdk.dev/docs/ai-sdk-core/tools-and-tool-calling)
- [构建代理](https://ai-sdk.dev/docs/agents/building-agents)
- [子代理](https://ai-sdk.dev/docs/agents/subagents)
- [工具消息展示](https://ai-sdk.dev/docs/ai-sdk-ui/chatbot-tool-usage)
- [消息持久化与校验](https://ai-sdk.dev/docs/ai-sdk-ui/chatbot-message-persistence)
- [运行时与工具上下文](https://ai-sdk.dev/docs/ai-sdk-core/runtime-and-tool-context)
