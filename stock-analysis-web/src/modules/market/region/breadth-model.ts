import type { Breadth } from './api'

// 左右两组使用同一分母。新高/新低仅比较触发事件的股票，不把其余样本计入新低。
export interface Distribution {
  left: number
  right: number
  percent: number
}

// 默认显示数量较多的一组，明确悬停时以指针所在侧为准。
export function gaugeReading(pair: Distribution, side: 0 | 1 | null) {
  const index = side ?? (pair.left >= pair.right ? 0 : 1)
  return {
    index,
    percent: index === 0 ? pair.percent : 100 - pair.percent,
    tied: side == null && pair.left === pair.right,
  }
}

// 从当前读数缓出到目标值，切换方向时沿用上一帧，避免回到零。
export function tweenPercent(from: number, to: number, progress: number) {
  const t = Math.max(0, Math.min(1, progress))
  return Math.round(to + (from - to) * (1 - t) ** 2)
}

export function counts(left?: number | null, right?: number | null): Distribution | null {
  if (left == null || right == null || !Number.isFinite(left + right) || left < 0 || right < 0 || left + right === 0) return null
  return { left, right, percent: Math.round(left / (left + right) * 100) }
}

// 后端以未取整的比例和该周期的有效样本发布结果，先恢复家数再做展示取整。
export function fromShare(value?: number | null, sample?: number) {
  if (value == null || value < 0 || value > 100 || !sample) return null
  const left = Math.round(value * sample / 100)
  return counts(left, sample - left)
}

export function breadthGroups(data: Breadth) {
  const { metrics, coverage } = data
  return [
    {
      kind: 'advance', title: '正在上涨和下跌', labels: ['正在上涨', '正在下跌'],
      options: [{ label: '当日', value: counts(metrics.advancers_count, metrics.decliners_count) }],
    },
    {
      kind: 'highs', title: '新高和新低', labels: ['新高', '新低'],
      options: data.chart.map(row => ({
        label: row.label, eligible: row.eligible,
        value: row.eligible ? counts(row.newHigh, row.newLow) : null,
      })),
    },
    {
      kind: 'average', title: '高于移动平均线', labels: ['高于', '不高于'],
      options: [20, 50, 200].map(days => ({
        label: days + '日',
        value: fromShare(metrics['pct_above_sma' + days], coverage?.['sma' + days]),
      })),
    },
    {
      kind: 'benchmark', title: '跑赢指数', labels: ['跑赢指数', '未跑赢'],
      options: [20, 63].map(days => ({
        label: days === 20 ? '1个月' : '3个月',
        value: fromShare(metrics['pct_outperforming_benchmark_' + days + 'd'], coverage?.['outperform_' + days + 'd']),
      })),
    },
  ]
}

// 四层共一百个点，按角度排列后着色，确保不同半径上的分界对齐。
const positions = [30, 27, 23, 20].flatMap((size, ring) => {
  const radius = 168 - 21 * ring
  return Array.from({ length: size }, (_, index) => {
    const angle = Math.PI * index / (size - 1)
    return { angle, x: -radius * Math.cos(angle), y: radius * Math.sin(angle) }
  })
}).sort((a,b) => a.angle - b.angle)

// 命中区域覆盖圆点间隙，中心空白与圆弧外部不触发提示。
export function gaugeSide(x: number, y: number, percentage: number): 0 | 1 | null {
  const radius = Math.hypot(x, y)
  if (radius < 92 || radius > 179 || y < -8) return null
  if (percentage === 0) return 1
  if (percentage === 100) return 0
  // 分界处各层点的间距略有差别，直接命中圆点时以该点的分组为准。
  const hit = positions.findIndex(point => (point.x - x) ** 2 + (point.y - y) ** 2 <= 36)
  if (hit !== -1) return hit < percentage ? 0 : 1
  return Math.atan2(Math.max(0, y), -x) / Math.PI * 100 < percentage ? 0 : 1
}

export function gaugePoints(percentage: number) {
  return positions.map(({ x, y }, index) => ({ x, y, group: index < percentage ? 'left' : 'right' }))
}
