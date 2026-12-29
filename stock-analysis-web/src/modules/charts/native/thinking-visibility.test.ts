import { describe, expect, it } from 'vitest'
import { isActiveThinkingGroup, isWaitingForActivity } from './thinking-visibility'

describe('思考点阵显示', () => {
  const reasoning = { type: 'reasoning', text: '分析行情' }
  const tool = { type: 'tool-call', toolCallId: 'call-1' }
  const empty = { type: 'text', text: '' }
  const answer = { type: 'text', text: '市场上涨' }

  it('首个片段和空文本占位期间保持等待点阵', () => {
    expect(isWaitingForActivity(true, [])).toBe(true)
    expect(isWaitingForActivity(true, [empty])).toBe(true)
    expect(isWaitingForActivity(true, [reasoning])).toBe(false)
    expect(isWaitingForActivity(false, [])).toBe(false)
  })

  it('片段完成后仍在生成时跨越工具和空文本间隙显示点阵', () => {
    expect(isActiveThinkingGroup(true, [reasoning, empty], [reasoning], true)).toBe(true)
    expect(isActiveThinkingGroup(true, [reasoning, tool, empty], [reasoning, tool], false)).toBe(true)
    expect(isActiveThinkingGroup(false, [reasoning, tool], [reasoning, tool], false)).toBe(false)
  })

  it('推理片段更新时不使用文本内容判断分组身份', () => {
    expect(isActiveThinkingGroup(true, [{ type: 'reasoning', text: '分析行情和新闻' }],
      [{ type: 'reasoning', text: '分析行情' }], true)).toBe(true)
    expect(isActiveThinkingGroup(true, [reasoning], [reasoning], false)).toBe(false)
  })

  it('正文开始后隐藏点阵，后续研究只显示在最新一组', () => {
    const nextTool = { type: 'tool-call', toolCallId: 'call-2' }
    expect(isActiveThinkingGroup(true, [reasoning, answer], [reasoning], false)).toBe(false)
    expect(isActiveThinkingGroup(true, [reasoning, answer, nextTool], [reasoning], false)).toBe(false)
    expect(isActiveThinkingGroup(true, [reasoning, answer, nextTool], [nextTool], false)).toBe(true)
  })
})
