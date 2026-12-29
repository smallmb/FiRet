import { describe, expect, it } from 'vitest'
import { clampSplitWidth, splitMaxWidth } from './copilot-split'

describe('AI 分栏宽度', () => {
  it('限制最小和最大宽度', () => {
    expect(clampSplitWidth(100, 1920)).toBe(280)
    expect(clampSplitWidth(900, 1920)).toBe(640)
    expect(clampSplitWidth(420, 1920)).toBe(420)
  })
  it('窄窗口为主页面保留空间', () => {
    expect(splitMaxWidth(1000)).toBe(450)
    expect(splitMaxWidth(801)).toBe(321)
    expect(clampSplitWidth(600, 801)).toBe(321)
  })
})
