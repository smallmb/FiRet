import type { Attachment } from '@assistant-ui/core'

// 已发送的图片可能以文件消息片段形式恢复。
export function isImageAttachment(attachment: Attachment): boolean {
  return attachment.type === 'image' || !!attachment.contentType?.startsWith('image/') ||
    !!attachment.content?.some(part => part.type === 'image' || (part.type === 'file' && part.mimeType.startsWith('image/')))
}

// 只展示内嵌图片，避免历史消息触发外部图片请求。
export function embeddedImageSource(attachment: Attachment): string | undefined {
  for (const part of attachment.content || []) {
    const source = part.type === 'image' ? part.image : part.type === 'file' && part.mimeType.startsWith('image/') ? part.data : ''
    if (/^data:image\/(png|jpeg|webp);base64,/i.test(source)) return source
  }
  return undefined
}
