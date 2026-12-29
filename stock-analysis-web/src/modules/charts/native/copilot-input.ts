import type { AttachmentAdapter, PendingAttachment, CompleteAttachment } from '@assistant-ui/core'
import type { InjectionKey } from 'vue'

// 发送中的用户消息先显示技能，恢复会话时使用已保存的消息元数据。
export const messageSkillsKey: InjectionKey<Map<string, string>> = Symbol('消息技能')

export interface CopilotSkill {
  id: string
  name: string
  description: string
  goal: string
  sections: { title: string; items: string[] }[]
  output: string
  configured: boolean
  default_prompt: string
}

// 技能说明沿用服务端内容，供光标提示和辅助技术共同读取。
export function skillCursorHint(skill: CopilotSkill): string {
  return [
    '目标', skill.goal,
    ...skill.sections.flatMap(section => [section.title, ...section.items.map(item => '• ' + item)]),
    '输出格式', skill.output, ...(!skill.configured ? ['分析规则待配置'] : []),
  ].join('\n')
}

const mediaByExtension: Record<string, string> = {
  txt: 'text/plain', log: 'text/plain', md: 'text/markdown', csv: 'text/csv', json: 'application/json',
  xml: 'application/xml', yaml: 'application/yaml', yml: 'application/yaml',
  png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp', pdf: 'application/pdf',
}

// 复用 SDK 的附件生命周期，限制可发送的格式和大小。
export const copilotAttachments: AttachmentAdapter = {
  accept: Object.keys(mediaByExtension).map(ext => '.' + ext).join(','),
  async add({ file }): Promise<PendingAttachment> {
    const media = mediaByExtension[file.name.split('.').at(-1)?.toLowerCase() || '']
    if (!media) throw new Error('不支持此文件格式。')
    if (file.size > 3 * 1024 * 1024) throw new Error('单个附件不能超过 3 MB。')
    return { id: crypto.randomUUID(), type: media.startsWith('image/') ? 'image' : 'document', name: file.name,
      contentType: media, file, status: { type: 'requires-action', reason: 'composer-send' } }
  },
  async send(attachment, options): Promise<CompleteAttachment> {
    const media = attachment.contentType || 'application/octet-stream'
    const url = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader()
      const abort = () => reader.abort()
      if (options?.signal?.aborted) { reject(options.signal.reason); return }
      options?.signal?.addEventListener('abort', abort, { once: true })
      reader.onloadend = () => options?.signal?.removeEventListener('abort', abort)
      reader.onload = () => resolve(String(reader.result))
      reader.onerror = () => reject(new Error('读取附件失败。'))
      reader.onabort = () => reject(new Error('附件读取已取消。'))
      reader.readAsDataURL(new Blob([attachment.file], { type: media }))
    })
    return { ...attachment, status: { type: 'complete' },
      content: [{ type: 'file', mimeType: media, filename: attachment.name, data: url }] }
  },
  async remove() {},
}

// 仅向模型保留最近三个附件，旧会话中的附件仍保存在本地供展示。
export function prepareCopilotBody(body: string): string {
  const request = JSON.parse(body) as { messages: { parts: { type: string; filename?: string }[] }[] }
  let remaining = 3
  const last = request.messages.at(-1)
  if ((last?.parts.filter(part => part.type === 'file').length ?? 0) > remaining) throw new Error('每次最多添加 3 个附件。')
  for (const message of [...request.messages].reverse()) {
    message.parts = [...message.parts].reverse().map(part => {
      if (part.type !== 'file') return part
      if (remaining-- > 0) return part
      return { type: 'text', text: `［较早的附件：${part.filename || '附件'}，本轮未传入］` }
    }).reverse()
  }
  return JSON.stringify(request)
}
