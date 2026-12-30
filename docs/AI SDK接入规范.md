# FiReT AI SDK 接入规范

## 适用范围

FiReT 后端通过 `back/app/adapters/news_ai` 统一封装 **Vercel AI SDK 7** 与 OpenAI 兼容适配器，承担模型推理调用、多步工具循环与前端 UI 消息流输出。所有研究规则、证券查询与新闻校验逻辑归属 Python 业务模块，SDK 层仅负责编排与传输。

模型接口地址、API Key 与模型名称均通过应用「设置 → 模型配置」集中管理，凭据仅存于服务端，不向浏览器暴露。

## 工具与代理设计规范

1. **工具定义**：使用 AI SDK 的 `tool({ description, inputSchema, execute })` 注册工具，入参校验统一使用 Zod。工具描述应明确数据覆盖范围、时间窗口与计量单位，`execute` 仅调用业务模块的只读查询入口。
2. **流式生成与步数控制**：交互式对话统一使用 `streamText` 并通过 `stopWhen: isStepCount(n)` 限定最大推理步数：
   - 主研究助手最多 **8 步**，末步关闭工具调用（`toolChoice: 'none'`）并汇总已取得证据；
   - 专业子代理最多 **5 步**，末步整理结论并返回主助手。
3. **专业代理编排**：可复用的领域研究代理使用 `ToolLoopAgent` 定义，通过 `instructions`、`tools` 与 `stopWhen` 严格限定职责与工具权限。主助手通过 `run_agent` 工具委派独立任务，只传递任务所需上下文，避免全量会话重复注入。
4. **取消信号透传**：将 SDK 传入的 `abortSignal` 透传至子代理与底层数据子进程，确保用户中止生成时立即释放模型连接与本地查询资源。
5. **技能工作流解耦**：研究技能以标准 `SKILL.md` 文件组织并通过 `use_skill` 按需加载；技能定义分析流程，代理负责执行推理与工具调用，二者职责分离。

## 消息流、会话与附件

- **UI 消息流**：前端基于 `@assistant-ui/vue` 消费 AI SDK 标准 UI 消息流，按调用编号顺序展示思考过程（`sendReasoning: true`）、工具入参、执行结果与异常状态。
- **会话持久化**：FastAPI 从流式响应增量保存文本、工具调用及结果，刷新页面后通过历史适配器恢复展示；支持单条消息删除与 `regenerate-message` 分支重新生成。
- **后续建议问题**：新会话根据页面上下文提供预设入口提示；回复完成后通过 `createSuggestionAdapter` 复用当前模型配置生成关联追问。
- **附件解析规范**：
  - 每轮最多上传 **3 个**附件，单文件不超过 **3 MB**；
  - 支持 `DOCX`、`XLSX`、`XLS`、`PPTX`、`RTF`、`PDF`、`PNG`、`JPEG`、`WebP` 及常见纯文本/代码格式；
  - 办公文档在服务端进行安全校验（限制压缩包条目数、解压总大小并拒绝 XML 外部实体声明）后提取正文与表格，提取上限为 12 万字；`XLSX` 公式以文本形式保留，不在服务端求值；图片与 PDF 的多模态解析能力取决于所选模型服务商。

## 服务端模块清单

| 能力模块 | 适配入口 | 核心 SDK 能力 |
| --- | --- | --- |
| 研究助手流式对话 | `back/app/adapters/news_ai/chart.mjs` | `streamText`、`isStepCount`、UI 消息流 |
| 数据工具与子代理 | `back/app/adapters/news_ai/research.mjs` | `tool`、`ToolLoopAgent`、Zod 校验 |
| 新闻事件结构化分析 | `back/app/adapters/news_ai/index.mjs` | `generateText`、`Output.object`、`embedMany` |
| 会话标题生成 | `back/app/adapters/news_ai/title.mjs` | `generateText` |
| 关联追问生成 | `back/app/adapters/news_ai/suggestions.mjs` | `generateText` |

> 不同 OpenAI 兼容服务商对工具调用、结构化 JSON 输出、思考参数（`reasoning`）与向量接口的支持存在差异。配置新模型时应通过设置页的「测试连接」验证连通性与结构化输出能力，业务链路测试优先使用本地模拟服务。

## 参考文档

- [AI SDK Core — Tools and Tool Calling](https://ai-sdk.dev/docs/ai-sdk-core/tools-and-tool-calling)
- [AI SDK — Building Agents](https://ai-sdk.dev/docs/agents/building-agents)
- [AI SDK — Subagents](https://ai-sdk.dev/docs/agents/subagents)
- [AI SDK UI — Chatbot Tool Usage](https://ai-sdk.dev/docs/ai-sdk-ui/chatbot-tool-usage)
- [AI SDK UI — Chatbot Message Persistence](https://ai-sdk.dev/docs/ai-sdk-ui/chatbot-message-persistence)
