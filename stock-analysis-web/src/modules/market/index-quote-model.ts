// 指数表格的字段、格式与排序保持独立，不依赖页面 DOM。
export type IndexView = 'overview' | 'performance' | 'technicals'
export type Tone = 'positive' | 'negative' | 'neutral'
export interface QuoteCell { text: string; tone: string }
export interface IndexQuoteRow { symbol: string; ticker: string; name: string; href: string; logo: string; cells: QuoteCell[]; asOf?: string | null }
export interface IndexColumn { field: string; label: string; description?: string }
export interface IndexQuotePage { title: string; columns: IndexColumn[]; rows: IndexQuoteRow[] }
export interface IndexSnapshot { capturedAt: string; source: string; symbols: Record<string, Record<string, number | null>> }

export type IndexMarket = 'CN' | 'HKEX'
export const INDEX_REGIONS = [['cn', '中国大陆'], ['hk', '香港']] as const
export const INDEX_COLUMNS: IndexColumn[] = [{ field: 'symbol', label: '商品代码' }, { field: 'price', label: '价格' }, { field: 'change_percent', label: '涨跌 %' }, { field: 'change', label: '涨跌' }, { field: 'high', label: '高' }, { field: 'low', label: '低' }, { field: 'Recommend.All', label: '技术评级' }]
export const INDEX_VIEWS: [IndexView, string][] = [['overview', '概览'], ['performance', '表现'], ['technicals', '技术指标']]
const column = (label: string, field: string): IndexColumn => ({ label, field, description: label })
export const PERFORMANCE_COLUMNS = [column('涨跌 %', 'change'), ...[['1周', 'W'], ['1月', '1M'], ['3月', '3M'], ['6月', '6M'], ['今年迄今', 'YTD'], ['1年', 'Y'], ['5年', '5Y'], ['10年', '10Y']].map(([label, code]) => column(label!, 'Perf.' + code))]
export const TECHNICAL_COLUMNS = [['技术评级', 'Recommend.All'], ['MA评级', 'Recommend.MA'], ['Osc评级', 'Recommend.Other'], ['RSI, 14', 'RSI'], ['Mom, 10', 'Mom'], ['AO动量震荡指标', 'AO'], ['CCI, 20', 'CCI20'], ['Stoch, 14,3', 'Stoch.K']].map(([label, field]) => column(label!, field!))

export function quoteSortValue(value: string | number | null | undefined): string | number | null {
  if (value == null || value === '' || value === '—') return null
  if (typeof value === 'number') return Number.isFinite(value) ? value : null
  const ratings: [string, number][] = [['强烈卖出', -2], ['强烈买入', 2], ['卖出', -1], ['买入', 1], ['中立', 0]]
  for (const [label, score] of ratings) if (value.includes(label)) return score
  const number = value.replaceAll('−', '-').replaceAll(',', '').match(/[+-]?\d+(?:\.\d+)?/)
  return number ? Number(number[0]) : null
}

export function indexMetric(value: number | null | undefined, field: string, view: IndexView): QuoteCell {
  if (value == null || !Number.isFinite(value)) return { text: '—', tone: 'neutral' }
  if (field.startsWith('Recommend.')) {
    const text = value > .5 ? '强烈买入' : value > .1 ? '买入' : value < -.5 ? '强烈卖出' : value < -.1 ? '卖出' : '中立'
    return { text, tone: value > .1 ? 'positive' : value < -.1 ? 'negative' : 'neutral' }
  }
  return { text: (view === 'performance' && value > 0 ? '+' : '') + value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + (view === 'performance' ? '%' : ''), tone: view === 'performance' ? value > 0 ? 'positive' : value < 0 ? 'negative' : 'neutral' : 'neutral' }
}

export function sortIndexRows(rows: IndexQuoteRow[], value: (row: IndexQuoteRow) => string | number | null, ascending: boolean): IndexQuoteRow[] {
  // 缺失值始终放在末尾；相等值保留原来顺序，避免切换列时出现无谓跳动。
  return [...rows].sort((left, right) => {
    const a = value(left), b = value(right)
    if (a == null || b == null) return a === b ? 0 : a == null ? 1 : -1
    const order = typeof a === 'number' && typeof b === 'number' ? a - b : String(a).localeCompare(String(b), 'zh-CN', { numeric: true })
    return ascending ? order : -order
  })
}
