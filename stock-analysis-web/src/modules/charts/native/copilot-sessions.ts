import type { UIMessage } from 'ai'
import type { GenericThreadHistoryAdapter, MessageFormatAdapter, ThreadHistoryAdapter } from '@assistant-ui/core'

// 会话编号由客户端在新建时生成，首次发送后由后端保存。
export interface CopilotSession {
  id: string
  title: string | null
  archived: number
  created_at: string
  updated_at: string
}
export interface CopilotSessionDetail extends CopilotSession { messages: UIMessage[] }

const endpoint = '/api/v1/copilot/threads'
async function request(path = '', init?: RequestInit) {
  const response = await fetch(endpoint + path, {
    ...init,
    headers: { 'Content-Type': 'application/json', 'x-firet-copilot': '1', ...init?.headers },
    cache: 'no-store',
  })
  if (!response.ok) throw new Error('会话记录操作失败，请检查本地服务。')
  return response
}
export async function listSessions(): Promise<CopilotSession[]> {
  return (await (await request()).json() as { threads: CopilotSession[] }).threads
}
export async function readSession(id: string): Promise<CopilotSessionDetail> {
  return await (await request('/' + encodeURIComponent(id))).json() as CopilotSessionDetail
}
export async function archiveSession(id: string, archived: boolean) {
  await request('/' + encodeURIComponent(id), { method: 'PATCH', body: JSON.stringify({ archived }) })
}
export async function deleteSession(id: string) {
  await request('/' + encodeURIComponent(id), { method: 'DELETE' })
}
// 消息操作只修改所属会话中的指定记录。
export async function deleteSessionMessage(threadId: string, messageId: string) {
  await request('/' + encodeURIComponent(threadId) + '/messages/' + encodeURIComponent(messageId), { method: 'DELETE' })
}

// 服务端负责保存流式消息，历史适配器负责向 SDK 提供恢复数据和删除操作。
export function createCopilotHistory(threadId: string, initialMessages: UIMessage[]): ThreadHistoryAdapter {
  let messages = [...initialMessages]
  return {
    scopeId: threadId,
    async load() { return { messages: [] } },
    async append() {},
    withFormat<TMessage, TStorage extends Record<string, unknown>>(
      format: MessageFormatAdapter<TMessage, TStorage>,
    ): GenericThreadHistoryAdapter<TMessage> {
      return {
        async load() {
          return { messages: messages.map((message, index) => {
            const { id, ...content } = message
            return format.decode({ id, parent_id: messages[index - 1]?.id ?? null,
              format: format.format, content: content as unknown as TStorage })
          }) }
        },
        // 请求开始及流式响应期间，后端已按消息编号写入 SQLite。
        async append() {},
        async delete(items) {
          const ids = [...new Set(items.map(item => format.getId(item.message)))]
          for (const id of ids) await deleteSessionMessage(threadId, id)
          messages = messages.filter(message => !ids.includes(message.id))
        },
      }
    },
  }
}
