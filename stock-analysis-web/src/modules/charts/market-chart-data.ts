import { requestRaw } from '../../platform/http'
import type { StockBarsResult, StockNewsResult } from '../stocks/types'
import { marketData } from '../market/site/market-site-api'
import type { Movers } from '../market/region/api'

// 报价使用榜单同一发布口径，禁止拿报价补造当天的开、高、低、收。
export async function loadQuote(symbol: string, signal: AbortSignal) {
  const market = symbol.startsWith('HKEX:') ? 'HKEX' : 'CN'
  const data = await marketData<Movers>('movers', { market, limit: 6 }, signal)
  return [...data.volume, ...data.volatile, ...data.gainers, ...data.losers].find(row => row.symbol === symbol)
}

export async function loadHistory(symbol: string, signal: AbortSignal) {
  const response = await requestRaw<{ data: StockBarsResult }>({
    url: '/stocks/' + encodeURIComponent(symbol) + '/bars', signal,
    params: { interval: '1D', range: '全部', adjust: 'none' },
  })
  const result = response.data.data
  if (result.symbol !== symbol || result.adjust !== 'none') throw new Error('行情标识或复权口径不匹配')
  return dailyBars(result.bars)
}

type PublishedNews = StockNewsResult['items'][number] & { publication_precision?: string }
export type ChartNews = Omit<StockNewsResult,'items'> & { items: PublishedNews[] }

// 同一媒体同一发布时间重复进入新闻库的标题只展示一次，保留独立来源。
export function distinctNews(items: PublishedNews[]) {
  const seen = new Set<string>()
  return items.filter(item => {
    if (!item.published_at || !item.publisher) return true
    const key = JSON.stringify([item.publisher, item.published_at, item.title.trim()])
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })
}

export async function loadNews(symbol: string, signal: AbortSignal) {
  const response = await requestRaw<ChartNews>({
    url: '/stocks/' + encodeURIComponent(symbol) + '/news', signal, params: { page: 1, page_size: 50 },
  })
  return { ...response.data, items: distinctNews(response.data.items) }
}

// 去掉无法绘制的记录，避免重复日期和乱序使图表失效。
export function dailyBars(rows: StockBarsResult['bars']) {
  const unique = new Map<string, { time:string; open:number; high:number; low:number; close:number; volume:number }>()
  for (const {time, open, high, low, close, volume} of rows) {
    if (typeof time !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(time) || open == null) continue
    if (![open,high,low,close].every(Number.isFinite) || low <= 0 || low > Math.min(open,close) || high < Math.max(open,close)) continue
    unique.set(time, {time,open,high,low,close,volume})
  }
  return [...unique.values()].sort((a,b) => a.time.localeCompare(b.time))
}

export type DailyBar = ReturnType<typeof dailyBars>[number]

// 从最新日线回溯自然月，月末对齐到目标月最后一个有效日期。
export function rangeStart(bars: DailyBar[], months: number) {
  const end = bars.at(-1)
  if (!end || !months) return 0
  const date = new Date(end.time)
  const originalDay = date.getUTCDate()
  date.setUTCMonth(date.getUTCMonth() - months, 1)
  const nextMonth = new Date(date)
  nextMonth.setUTCMonth(date.getUTCMonth() + 1, 0)
  date.setUTCDate(Math.min(originalDay, nextMonth.getUTCDate()))
  const cutoff = date.toISOString().slice(0,10)
  return Math.max(0, bars.findIndex(b => b.time >= cutoff))
}

// 当天有日线才落标记。非交易日和最新日线之后的新闻仍在新闻栏按原时间展示。
export function newsMarkers(bars: DailyBar[], items: StockNewsResult['items']) {
  const dates = new Set(bars.map(bar => bar.time))
  const counts = new Map<string,number>()
  for (const item of items) {
    const day = item.published_at?.slice(0,10)
    if (day && dates.has(day)) counts.set(day, (counts.get(day) ?? 0) + 1)
  }
  return [...counts.entries()].sort(([a],[b]) => a.localeCompare(b))
}
