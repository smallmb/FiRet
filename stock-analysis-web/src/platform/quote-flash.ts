export type FlashDirection = 'up' | 'down' | null

export interface DiffSegments {
  prefix: string
  changed: string
}

/**
 * 参照 TradingView 局部跳动高亮规则，将新报价拆为「未变化前缀 + 变化尾数」。
 * 例如 '12,821.85' -> '12,821.99' 返回 { prefix: '12,821.', changed: '99' }；
 * 位数长度变化（如 '99.98' -> '100.02'）时高亮完整数值。
 */
export function splitChangedSuffix(prevText: string, nextText: string): DiffSegments {
  if (!prevText || !nextText || prevText === nextText) {
    return { prefix: nextText, changed: '' }
  }
  if (prevText.length !== nextText.length) {
    return { prefix: '', changed: nextText }
  }
  let idx = 0
  while (idx < nextText.length && prevText[idx] === nextText[idx]) idx++
  return {
    prefix: nextText.slice(0, idx),
    changed: nextText.slice(idx),
  }
}

/** 仅在两次有效数值真实变化时判定跳动方向，首次加载或空值不闪烁。 */
export function resolveTickDirection(
  prevValue: number | null | undefined,
  nextValue: number | null | undefined,
): FlashDirection {
  if (prevValue == null || nextValue == null) return null
  if (!Number.isFinite(prevValue) || !Number.isFinite(nextValue)) return null
  if (nextValue > prevValue) return 'up'
  if (nextValue < prevValue) return 'down'
  return null
}
