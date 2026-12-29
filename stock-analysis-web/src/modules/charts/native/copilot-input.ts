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
  tsv: 'text/tab-separated-values', html: 'text/html', htm: 'text/html',
  // 配置和代码文件仅作为文本资料发送。
  toml: 'text/plain', sql: 'text/plain', ini: 'text/plain', py: 'text/plain', js: 'text/plain',
  ts: 'text/plain', tsx: 'text/plain', jsx: 'text/plain', vue: 'text/plain', css: 'text/plain',
  docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  pptx: 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
  xls: 'application/vnd.ms-excel', rtf: 'application/rtf',
  png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp', pdf: 'application/pdf',
}

// 保存已读取的文件数据，发送时直接复用，避免重复读取。
const preparedFiles = new WeakMap<File, string>()

// 分段转换以避免大数组展开时超出函数参数限制。
function bytesToBase64(bytes: Uint8Array): string {
  const parts: string[] = []
  for (let offset = 0; offset < bytes.length; offset += 8192) {
    parts.push(String.fromCharCode(...bytes.subarray(offset, offset + 8192)))
  }
  return btoa(parts.join(''))
}

// 复用 SDK 的附件生命周期，读取进度用于输入区的准备动画。
export const copilotAttachments: AttachmentAdapter = {
  accept: Object.keys(mediaByExtension).map(ext => '.' + ext).join(','),
  async *add({ file }): AsyncGenerator<PendingAttachment, void> {
    const media = mediaByExtension[file.name.split('.').at(-1)?.toLowerCase() || '']
    if (!media) throw new Error('不支持此文件格式，请使用 Word（DOCX）、Excel（XLSX、XLS）、PPTX、RTF、PDF、图片或文本。')
    if (file.size > 3 * 1024 * 1024) throw new Error('单个附件不能超过 3 MB。')
    const attachment: PendingAttachment = { id: crypto.randomUUID(), type: media.startsWith('image/') ? 'image' : 'document',
      name: file.name, contentType: media, file, status: { type: 'requires-action', reason: 'composer-send' } }
    yield { ...attachment, status: { type: 'running', reason: 'uploading', progress: 0 } }
    const bytes = new Uint8Array(file.size)
    const chunkSize = 64 * 1024
    for (let offset = 0; offset < file.size; offset += chunkSize) {
      const chunk = new Uint8Array(await file.slice(offset, offset + chunkSize).arrayBuffer())
      bytes.set(chunk, offset)
      yield { ...attachment, status: { type: 'running', reason: 'uploading', progress: Math.round((offset + chunk.length) / file.size * 100) } }
    }
    preparedFiles.set(file, `data:${media};base64,${bytesToBase64(bytes)}`)
    yield attachment
  },
  async send(attachment, options): Promise<CompleteAttachment> {
    const media = attachment.contentType || 'application/octet-stream'
    if (options?.signal?.aborted) throw options.signal.reason
    const url = preparedFiles.get(attachment.file) ?? await new Promise<string>((resolve, reject) => {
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
