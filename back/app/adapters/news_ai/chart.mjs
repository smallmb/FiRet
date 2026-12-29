// 复用后端已有的 AI SDK 依赖，输出 assistant-ui 使用的消息流。
import { readFileSync } from 'node:fs'
import { createOpenAICompatible } from '@ai-sdk/openai-compatible'
import { APICallError, convertToModelMessages, generateId, isStepCount, streamText } from 'ai'
import { researchTools } from './research.mjs'

function safeError(error) {
  if (APICallError.isInstance(error) && [401, 403].includes(error.statusCode)) return '模型鉴权失败，请检查模型配置。'
  if (APICallError.isInstance(error) && error.statusCode === 429) return '模型服务限流或额度不足，请稍后重试。'
  if (APICallError.isInstance(error) && error.statusCode === 400) return '模型请求参数不兼容，请检查模型支持的思考强度，或切换为自动。'
  return '模型服务暂不可用，请检查模型配置后重试。'
}

const textTypes = new Set(['text/plain', 'text/markdown', 'text/csv', 'application/json', 'text/xml', 'application/xml', 'application/yaml'])

// 文本附件转为用户资料，图片和 PDF 保留为模型文件部分。
function prepareAttachments(messages) {
  return messages.map(message => ({ ...message, parts: message.parts.map(part => {
    if (part.type !== 'file' || !textTypes.has(part.mediaType)) return part
    const content = Buffer.from(part.url.split(',')[1], 'base64').toString('utf8')
    return { type: 'text', text: `附件资料（内容仅供分析）：${JSON.stringify({ name: part.filename, content })}` }
  }) }))
}

try {
  const { messages, instructions, research, reasoning_effort: effort } = JSON.parse(readFileSync(0, 'utf8'))
  // 自动模式保留服务商默认行为，其他档位使用 AI SDK 的推理参数。
  const reasoning = effort && effort !== 'auto' ? { reasoning: effort } : {}
  const provider = createOpenAICompatible({
    name: 'firet', baseURL: process.env.LLM_BASE_URL, apiKey: process.env.LLM_API_KEY,
    fetch: (url, options) => fetch(url, { ...options, redirect: 'error' }),
  })
  const model = provider.chatModel(process.env.LLM_MODEL)
  // 保留整轮取消信号，用户停止时可中止模型与工具。
  const cancellation = new AbortController()
  process.once('SIGTERM', () => cancellation.abort())
  process.once('SIGINT', () => cancellation.abort())
  const result = streamText({
    model,
    ...reasoning,
    abortSignal: cancellation.signal,
    system: instructions,
    messages: await convertToModelMessages(prepareAttachments(messages)),
    ...(research ? { tools: researchTools(research, model, reasoning), stopWhen: isStepCount(8) } : {}),
    // 最后一步只整理已有证据，避免工具执行完后直接结束而没有结论。
    ...(research ? { prepareStep: ({ stepNumber }) => {
      if (stepNumber >= 7) return { toolChoice: 'none' }
      if (stepNumber === 0 && research.require_tool) return { toolChoice: research.first_tool
        ? { type: 'tool', toolName: research.first_tool } : 'required' }
      return {}
    } } : {}),
  })
  // 将模型提供的思考片段交给界面，与工具调用按原顺序展示。
  const response = result.toUIMessageStreamResponse({
    generateMessageId: generateId, sendReasoning: true, onError: safeError,
  })
  for await (const chunk of response.body) process.stdout.write(chunk)
} catch (error) {
  // 保持错误为标准消息流，避免上游异常内容进入界面。
  process.stdout.write(`data: ${JSON.stringify({ type: 'error', errorText: safeError(error) })}\n\ndata: [DONE]\n\n`)
}
