// 分区跳转使用可取消的统一动画，途中锁定选中项，避免滚动高亮来回闪动。
export function createSectionScroll(onFinish: () => void) {
  let frame = 0
  function cancel(): void { cancelAnimationFrame(frame); frame = 0 }
  function to(element: HTMLElement, offset: number): void {
    cancel()
    const start = window.scrollY
    const destination = Math.max(0, Math.min(element.getBoundingClientRect().top + start - offset,
      document.documentElement.scrollHeight - innerHeight))
    const distance = destination - start
    if (matchMedia('(prefers-reduced-motion: reduce)').matches || Math.abs(distance) < 2) {
      window.scrollTo({ top: destination, behavior: 'instant' }); onFinish(); return
    }
    const duration = Math.min(1050, Math.max(420, Math.abs(distance) * 0.32))
    const began = performance.now()
    const tick = (now: number) => {
      const progress = Math.min(1, (now - began) / duration)
      const eased = progress < .5 ? 4 * progress ** 3 : 1 - (-2 * progress + 2) ** 3 / 2
      window.scrollTo({ top: start + distance * eased, behavior: 'instant' })
      if (progress < 1) frame = requestAnimationFrame(tick)
      else { frame = 0; onFinish() }
    }
    frame = requestAnimationFrame(tick)
  }
  return { to, cancel }
}
