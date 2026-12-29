import { describe, expect, it } from 'vitest'
import { breadthGroups, counts, fromShare, gaugePoints, gaugeSide, gaugeReading, tweenPercent } from './breadth-model'
import type { Breadth } from './api'

// 覆盖不同分母、无样本、真实零值和半圆边界，防止刷新后提示与图例不一致。
describe('市场广度', () => {
  it('默认取较大侧，换边和离开时从当前数字接续', () => {
    const pair = counts(52, 48)!
    expect(gaugeReading(pair, null)).toMatchObject({ index: 0, percent: 52 })
    expect(gaugeReading(pair, 1)).toMatchObject({ index: 1, percent: 48 })
    expect(gaugeReading(counts(23, 77)!, null)).toMatchObject({ index: 1, percent: 77 })
    expect(gaugeReading(counts(1, 1)!, null).tied).toBe(true)
    expect(gaugeReading(counts(1, 1)!, 0).tied).toBe(false)
    const frames = [0, 0.25, 0.5, 1].map(t => tweenPercent(52, 48, t))
    expect(frames).toEqual([52, 50, 49, 48])
    expect(tweenPercent(frames[1], 52, 0)).toBe(50)
    expect(tweenPercent(48, 52, 1)).toBe(52)
  })

  it('缺失或无有效样本时不假造比例，有效的零值可以展示', () => {
    expect(counts(null, 3)).toBeNull()
    expect(counts(0, 0)).toBeNull()
    expect(fromShare(45, 0)).toBeNull()
    expect(fromShare(null, 100)).toBeNull()
    expect(fromShare(101, 100)).toBeNull()
    expect(fromShare(0, 100)).toEqual({ left: 0, right: 100, percent: 0 })
  })

  it('新高新低、均线和跑赢指数各用自己的有效样本', () => {
    const data: Breadth = {
      session_date: '2026-12-11', snapshot_mode: 'intraday_delayed', snapshot_stale: false,
      sample_size: 100, universe_size: 130, benchmark_name: '上证综合指数',
      metrics: { advancers_count: 52, decliners_count: 48, pct_above_sma20: 62.5, pct_outperforming_benchmark_63d: 60 },
      coverage: { sma20: 8, outperform_63d: 5 },
      chart: [{ label: '1周', newHigh: 12, newLow: 4, eligible: 70, highLowPercent: null }],
    }
    const groups = breadthGroups(data)
    expect(groups[0].options[0].value?.percent).toBe(52)
    expect(groups[1].options[0].value?.percent).toBe(75)
    expect(groups[2].options[0].value?.left).toBe(5)
    expect(groups[3].options[0].value).toBeNull()
    expect(groups[3].options[1].value?.left).toBe(3)
  })

  it('图表左右两侧可分辨，移入中心或移出外圈关闭提示', () => {
    expect(gaugeSide(-128, 50, 54)).toBe(0)
    expect(gaugeSide(128, 50, 54)).toBe(1)
    expect(gaugeSide(0, 128, 54)).toBe(0)
    expect(gaugeSide(0, 128, 45)).toBe(1)
    expect(gaugeSide(0, 50, 54)).toBeNull()
    expect(gaugeSide(170, 170, 54)).toBeNull()
    expect(gaugeSide(130, 15, 100)).toBe(0)
    expect(gaugeSide(-130, 15, 0)).toBe(1)
  })

  it('四层圆点总数固定，左右比例与图例一致', () => {
    for (const share of [0, 1, 47, 54, 99, 100]) {
      const points = gaugePoints(share)
      expect(points).toHaveLength(100)
      for (const point of points) {
        expect(gaugeSide(point.x, point.y, share)).toBe(point.group === 'left' ? 0 : 1)
      }
      expect(points.filter(point => point.group === 'left')).toHaveLength(share)
    }
  })
})
