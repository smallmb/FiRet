import { marketData, type StockQuote, type MacroSeries } from '../site/market-site-api'

export type Region = 'CN' | 'HKEX'
export interface Snapshot {
  session_date: string
  quote_as_of?: string
  snapshot_mode: string
  snapshot_stale: boolean
}
// 社区名单时间与个股行情时间可能不同，分别保留。
export interface RegionQuote extends StockQuote {
  market_status?: 'open' | 'closed' | 'break'
  quote_age_seconds?: number | null
  as_of?: string
  list_as_of?: string
}
export interface Listing {
  symbol: string
  name: string
  listing_date: string
  source_api: string
  fetched_at: string
  logo_url: string | null
}
export interface PreviewPoint {
  time: string
  value: number
}
export interface Movers extends Snapshot {
  previews?: Record<string, PreviewPoint[]>
  preview_error?: boolean
  volume: RegionQuote[]
  volatile: RegionQuote[]
  gainers: RegionQuote[]
  losers: RegionQuote[]
  is_partial: boolean
  ranked_count: number
  quote_universe_count: number
}
export interface Breadth extends Snapshot {
  benchmark_symbol?: string
  sample_size: number
  universe_size: number
  benchmark_name: string
  metrics: Record<string, number | null>
  coverage: Record<string, number>
  chart: { label: string; eligible: number; newHigh: number | null; newLow: number | null; highLowPercent: number | null }[]
}
export interface Report {
  symbol: string
  name: string
  report_period: string
  disclosure_date: string
  eps: number | null
  currency: string | null
  source: string
}

// 市场查询复用统一 Axios 客户端，保留延时、覆盖和数据日期。
export const queries = {
  trends: async (market: Region, signal: AbortSignal) =>
    (await marketData<{items: RegionQuote[]}>('community-trends', { market }, signal)).items,
  breadth: (market: Region, signal: AbortSignal) => marketData<Breadth>('breadth', { market }, signal),
  movers: (market: Region, signal: AbortSignal) => marketData<Movers>('movers', { market, limit: 6, include_preview: true }, signal),
  listings: (market: Region, signal: AbortSignal) => marketData<Listing[]>('listing-calendar', { market }, signal),
  calendar: (market: Region, signal: AbortSignal) => marketData<Report[]>('report-calendar', { market }, signal),
  macro: (_: Region, signal: AbortSignal) => marketData<MacroSeries[]>('macro', {}, signal),
}

export function snapshotLabel(row: Snapshot) {
  const time = row.quote_as_of?.slice(11, 16)
  return [row.session_date, row.snapshot_mode === 'intraday_delayed' ? '盘中延时' : '收盘',
    time && '截至 ' + time, row.snapshot_stale && '最新数据待更新'].filter(Boolean).join(' · ')
}
