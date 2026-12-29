// 每种波形以连续时间计算亮度，便于在波形之间交叉过渡。
export const DOT_PATTERNS = ['diagonal', 'horizontal', 'vertical', 'radial', 'spiral', 'checker'] as const
export type DotPattern = typeof DOT_PATTERNS[number]

export function nextDotPattern(current: DotPattern, random = Math.random): DotPattern {
  const others = DOT_PATTERNS.filter(pattern => pattern !== current)
  return others[Math.min(others.length - 1, Math.floor(random() * others.length))]!
}

export function dotBrightness(pattern: DotPattern, index: number, time: number): number {
  const x = index % 4
  const y = Math.floor(index / 4)
  const dx = x - 1.5
  const dy = y - 1.5
  const radius = Math.hypot(dx, dy)
  const phase = time * 3.6
  let wave: number
  switch (pattern) {
    case 'diagonal': wave = Math.sin((x + y) * 0.95 - phase); break
    case 'horizontal': wave = Math.sin(x * 1.35 - phase); break
    case 'vertical': wave = Math.sin(y * 1.35 - phase); break
    case 'radial': wave = Math.sin(radius * 2.8 - phase); break
    case 'spiral': wave = Math.sin(Math.atan2(dy, dx) * 2 + radius * 1.3 - phase); break
    case 'checker': wave = Math.sin(phase + ((x + y) % 2) * Math.PI + radius * 0.55); break
  }
  return (wave + 1) / 2
}

export function blendDots(previous: DotPattern, current: DotPattern, index: number, time: number, progress: number): number {
  // 平滑步进让切换开始和结束时的速度自然衔接。
  const t = Math.max(0, Math.min(1, progress))
  const eased = t * t * (3 - 2 * t)
  return dotBrightness(previous, index, time) * (1 - eased) + dotBrightness(current, index, time) * eased
}
