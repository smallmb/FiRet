import { afterEach, describe, expect, it, vi } from 'vitest'
import type { IChartApi } from 'lightweight-charts'
import { animateLogicalRange, prefersReducedMotion } from './chart-transition'

function createMockChart(initial = { from: 0, to: 100 }) {
  let current = { ...initial }
  const calls: Array<{ from: number; to: number }> = []
  const chart = {
    timeScale: () => ({
      getVisibleLogicalRange: () => current,
      setVisibleLogicalRange: (range: { from: number; to: number }) => {
        current = { ...range }
        calls.push(current)
      },
    }),
  } as unknown as IChartApi
  return { chart, calls, getCurrent: () => current }
}

describe('chart-transition', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('在开启减少动画偏好时立即落位目标区间', () => {
    vi.stubGlobal('document', { documentElement: { dataset: { reducedMotion: 'true' } } })
    expect(prefersReducedMotion()).toBe(true)
    const { chart, calls } = createMockChart({ from: 0, to: 480 })
    animateLogicalRange(chart, { from: 450, to: 480 }, { duration: 480 })
    expect(calls).toEqual([{ from: 450, to: 480 }])
  })

  it('正常模式下按缓动曲线逐帧平滑过渡到目标逻辑区间', () => {
    const frames: FrameRequestCallback[] = []
    let now = 1000
    vi.stubGlobal('document', { documentElement: { dataset: {} } })
    vi.stubGlobal('window', { matchMedia: () => ({ matches: false }) })
    vi.spyOn(performance, 'now').mockImplementation(() => now)
    vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => {
      frames.push(cb)
      return frames.length
    })
    vi.stubGlobal('cancelAnimationFrame', () => {})

    const { chart, calls, getCurrent } = createMockChart({ from: 0, to: 480 })
    animateLogicalRange(chart, { from: 450, to: 480 }, { duration: 400 })
    expect(frames.length).toBe(1)

    now = 1200
    frames.shift()!(now)
    expect(calls.length).toBe(1)
    expect(getCurrent().from).toBeGreaterThan(300)
    expect(getCurrent().from).toBeLessThan(450)

    now = 1400
    frames.shift()!(now)
    expect(getCurrent()).toEqual({ from: 450, to: 480 })
    expect(frames.length).toBe(0)
  })
})
