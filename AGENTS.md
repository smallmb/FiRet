# FiReT development architecture

- Architecture goal: maintainability, not a mandatory directory template. Before writing code ask: which business owns this rule/data; what causes it to change; who depends on whom?
- Use a modular monolith. External protocols, credentials, request/parsing and provider-specific normalization go in adapters. Internal domain rules, storage and query logic belong to the responsible business module. Entrypoints compose HTTP/CLI/workers; platform owns reusable infrastructure.
- Do not create empty controller/service/repository/domain packages mechanically. Split only for a real independent responsibility. Use lightweight functions/protocols rather than speculative abstractions.
- Business, platform and adapter code must never import HTTP route implementations; HTTP routes may call business public entry points. Adapters must not write domain tables. Keep provider timestamps, provenance, classification and currency/adjustment conventions intact. Prefer injected interfaces when a genuine interchangeable source is required.
- Preserve API URLs, database schema, task checkpoints, credentials, 15-minute market release rule, news publication timestamps and current UI unless explicitly asked to change them. Keep old import/CLI entry points until migration verification.
- Before moving code: inspect existing work, make a recoverable backup; after changes: tests, database migration/metadata check, actual process/API validation. Never reset database or overwrite unrelated user changes.

## 中文长期约定
外部适配 + 内部按业务模块聚合。架构以好维护为核心，写代码前回答：这段代码属于谁负责的业务？它因什么而变化？它应该依赖什么？不单纯按技术层或功能分包，不硬套模板。按真实复杂度拆分，避免过度设计、万能公共目录、循环依赖和业务逻辑散落。先理解现有代码及数据口径，再进行增量改动和验证。

## AI 工具与代理

- 开发 AI 功能前阅读 [AI SDK 接入规范](docs/AI%20SDK接入规范.md)。沿用现有 Vercel AI SDK、模型设置和 Vue 侧栏。
- 工具使用 SDK 的 `tool`、`inputSchema` 和 `execute`，复用业务模块的只读查询。多步骤调用使用 SDK 停止条件，传递取消信号。
- 可复用的专业代理使用 `ToolLoopAgent`。主助手通过工具委派时传递任务与取消信号，按职责提供工具。技能工作流程保存在现有 `SKILL.md`。
- 保留工具调用与结果的消息编号和状态，验证流式显示及会话恢复。新增工具以本地模拟模型测试，真实模型能力另行验证。
