import { describe, expect, it } from 'vitest'
import { blendDots, DOT_PATTERNS, dotBrightness, nextDotPattern } from './thinking-dots'

describe('思考点阵', () => {
  it('各波形亮度保持在有效范围内', () => {
    for (const pattern of DOT_PATTERNS) {
      for (let index = 0; index < 16; index++) {
        for (const time of [0, 0.5, 3, 12]) {
          const value = dotBrightness(pattern, index, time)
          expect(value).toBeGreaterThanOrEqual(0)
          expect(value).toBeLessThanOrEqual(1)
        }
      }
    }
  })

  it('随机切换时不会连续选择同一波形', () => {
    for (const pattern of DOT_PATTERNS) {
      for (const random of [0, 0.25, 0.5, 0.75, 0.999]) {
        expect(nextDotPattern(pattern, () => random)).not.toBe(pattern)
      }
    }
  })

  it('过渡从旧波形平滑到新波形', () => {
    const args = ['diagonal', 'spiral', 6, 2] as const
    expect(blendDots(...args, 0)).toBeCloseTo(dotBrightness('diagonal', 6, 2))
    expect(blendDots(...args, 1)).toBeCloseTo(dotBrightness('spiral', 6, 2))
    expect(blendDots(...args, 0.5)).toBeCloseTo((dotBrightness('diagonal', 6, 2) + dotBrightness('spiral', 6, 2)) / 2)
  })
})
