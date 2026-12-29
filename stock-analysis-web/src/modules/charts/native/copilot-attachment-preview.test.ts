import { describe, expect, it } from 'vitest'
import type { Attachment } from '@assistant-ui/core'
import { embeddedImageSource, isImageAttachment } from './copilot-attachment-preview'
import { copilotAttachments } from './copilot-input'

// 模拟发送后从会话中恢复的附件。
function fileAttachment(data: string, mimeType: string): Attachment {
  return { id: 'file', type: 'document', name: '图片', status: { type: 'complete' },
    content: [{ type: 'file', mimeType, data }] }
}

describe('图片附件预览', () => {
  it('识别恢复后的内嵌图片文件', () => {
    const image = fileAttachment('data:image/png;base64,YQ==', 'image/png')
    expect(isImageAttachment(image)).toBe(true)
    expect(embeddedImageSource(image)).toBe('data:image/png;base64,YQ==')
  })

  it('不加载远程图片和非图片附件', () => {
    expect(embeddedImageSource(fileAttachment('https://example.com/a.png', 'image/png'))).toBeUndefined()
    const document = fileAttachment('data:application/pdf;base64,YQ==', 'application/pdf')
    expect(isImageAttachment(document)).toBe(false)
    expect(embeddedImageSource(document)).toBeUndefined()
  })

  it('准备图片后发送相同的内嵌数据', async () => {
    const file = new File(['abc'], '测试.png', { type: 'image/png' })
    const result = copilotAttachments.add({ file })
    if (!(Symbol.asyncIterator in result)) throw new Error('预期附件进度迭代器')
    const states = []
    for await (const attachment of result) states.push(attachment)
    expect(states[0]?.status.type).toBe('running')
    const ready = states.at(-1)!
    expect(ready.status.type).toBe('requires-action')
    const sent = await copilotAttachments.send(ready)
    expect(embeddedImageSource(sent)).toBe('data:image/png;base64,YWJj')
  })

  it.each([
    ['报告.docx', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'],
    ['表格.xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'],
    ['演示.pptx', 'application/vnd.openxmlformats-officedocument.presentationml.presentation'],
    ['旧表.xls', 'application/vnd.ms-excel'], ['文本.rtf', 'application/rtf'],
    ['数据.tsv', 'text/tab-separated-values'], ['网页.html', 'text/html'], ['配置.toml', 'text/plain'],
  ])('接受 %s 并保留文件类型', async (name, media) => {
    const result = copilotAttachments.add({ file: new File(['abc'], name) })
    if (!(Symbol.asyncIterator in result)) throw new Error('预期附件进度迭代器')
    const states = []
    for await (const attachment of result) states.push(attachment)
    const sent = await copilotAttachments.send(states.at(-1)!)
    expect(sent.contentType).toBe(media)
    expect(sent.content[0]).toMatchObject({ type: 'file', mimeType: media, filename: name })
  })
})
