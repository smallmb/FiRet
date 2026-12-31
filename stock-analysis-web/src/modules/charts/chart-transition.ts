import type { IChartApi } from 'lightweight-charts'

export interface LogicalRange {
  from: number
  to: number
}

const activeRangeFrames = new WeakMap<IChartApi, number>()
const activeRevealAnims = new WeakMap<HTMLElement, Animation>()

/** 同时尊重系统 prefers-reduced-motion 与 FiReT 设置中心的「减少动画」偏好。 */
export function prefersReducedMotion(): boolean {
  if (typeof document !== 'undefined' && document.documentElement.dataset.reducedMotion === 'true') {
    return true
  }
  if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches
  }
  return false
}

export function cancelRangeAnimation(chart: IChartApi | undefined): void {
  if (!chart) return
  const frame = activeRangeFrames.get(chart)
  if (frame !== undefined) {
    cancelAnimationFrame(frame)
    activeRangeFrames.delete(chart)
  }
}

/**
 * 平滑缩放/平移 Lightweight Charts 可视逻辑区间，模拟参考视频中随时间窗口缩放曲线拉伸与纵轴自适应过渡。
 * 连续切换周期时自动从当前中途位置平滑转向新目标，绝不抖动，且每帧只渲染真实行情点。
 */
export function animateLogicalRange(
  chart: IChartApi | undefined,
  target: LogicalRange,
  options: { duration?: number } = {},
): () => void {
  if (!chart) return () => {}
  cancelRangeAnimation(chart)

  const duration = options.duration ?? 460
  const timeScale = chart.timeScale()
  const current = timeScale.getVisibleLogicalRange()

  if (
    prefersReducedMotion() ||
    duration <= 0 ||
    !current ||
    !Number.isFinite(current.from) ||
    !Number.isFinite(current.to) ||
    (Math.abs(current.from - target.from) < 0.08 && Math.abs(current.to - target.to) < 0.08)
  ) {
    timeScale.setVisibleLogicalRange(target)
    return () => {}
  }

  const startFrom = current.from
  const startTo = current.to
  const deltaFrom = target.from - startFrom
  const deltaTo = target.to - startTo
  const startedAt = performance.now()

  const step = (now: number) => {
    const progress = Math.min(1, (now - startedAt) / duration)
    // Quartic ease-out：起始响应迅捷，末端舒缓落位，贴合金融走势缩放手感。
    const eased = 1 - Math.pow(1 - progress, 4)
    try {
      timeScale.setVisibleLogicalRange({
        from: startFrom + deltaFrom * eased,
        to: startTo + deltaTo * eased,
      })
    } catch {
      activeRangeFrames.delete(chart)
      return
    }
    if (progress < 1) {
      activeRangeFrames.set(chart, requestAnimationFrame(step))
    } else {
      activeRangeFrames.delete(chart)
    }
  }

  activeRangeFrames.set(chart, requestAnimationFrame(step))
  return () => cancelRangeAnimation(chart)
}

/**
 * 切换不同时间粒度（分时 ↔ 日线）或不同标的时，对图表容器执行轻柔的渐显过渡，避免硬切或闪白。
 */
export function animateChartReveal(
  element: HTMLElement | undefined,
  options: { duration?: number } = {},
): void {
  if (!element || prefersReducedMotion() || typeof element.animate !== 'function') return
  const prev = activeRevealAnims.get(element)
  if (prev) prev.cancel()
  const anim = element.animate(
    [
      { opacity: 0.52, transform: 'translateY(3px)' },
      { opacity: 1, transform: 'translateY(0px)' },
    ],
    {
      duration: options.duration ?? 280,
      easing: 'cubic-bezier(0.22, 1, 0.36, 1)',
      fill: 'none',
    },
  )
  activeRevealAnims.set(element, anim)
  anim.onfinish = () => {
    if (activeRevealAnims.get(element) === anim) activeRevealAnims.delete(element)
  }
  anim.oncancel = () => {
    if (activeRevealAnims.get(element) === anim) activeRevealAnims.delete(element)
  }
}
