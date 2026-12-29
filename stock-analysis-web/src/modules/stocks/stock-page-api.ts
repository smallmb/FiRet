import { requestRaw } from '../../platform/http'
import type { StockDetail, StockBarsResult, StockNewsItem } from './types'

export interface Metric { value: number | null; currency?: string; unit?: string; source?: string }
export interface FinancialPeriod { period: string; metrics: Record<string, Metric>; report_types?: string[]; cumulative_ytd?: boolean }
export interface FinancialReport { report: { report_period: string; report_type: string; disclosure_date: string | null; source_url?: string | null }; metrics: Record<string, Metric> }
export interface Fundamentals {
  profile?: { source_api?: string; fetched_at?: string; legal_name?: string; english_name?: string; website?: string; founded_on?: string; headquarters?: string; industry?: string; employee_count?: number | null; description?: string; ceo?: string }
  valuation?: Record<string, number | string | null>; metrics?: { code: string; name: string; value: number | null; unit?: string }[]
}
export interface Dividend { event_id: number; ex_date: string | null; report_period: string | null; cash_dividend_per_share: number | null; raw_description?: string }
export interface StockPageBundle { detail: StockDetail; fundamentals: Fundamentals; trends: FinancialPeriod[]; reports: FinancialReport[]; dividends: Dividend[]; valuations: Record<string,string|number|null>[]; beta: number | null; listing: string | null }
export interface StockNewsPage { items: StockNewsItem[]; total: number; page: number; page_size: number; has_more?: boolean }
export interface StoredRating { overall_score: number | null; overall_buy: number; overall_neutral: number; overall_sell: number; oscillator_buy: number; oscillator_neutral: number; oscillator_sell: number; ma_buy: number; ma_neutral: number; ma_sell: number; as_of?: string; calculation_version: string; adjust_mode: string }
export interface StoredIndicator { indicator_code: string; value: number | null; signal: number | null; calculation_version: string; adjust_mode: string }

// 股票页面业务统一经 Axios 访问原接口，取消信号由持有页面的组件传入。
async function read<T>(symbol: string, suffix: string, signal: AbortSignal, params?: Record<string, string | number>) {
  return (await requestRaw<T>({ url: `/stocks/${encodeURIComponent(symbol)}${suffix}`, signal, params, timeout: 12_000 })).data
}
export async function getStockPage(symbol: string, signal: AbortSignal): Promise<StockPageBundle> {
  const [quote, facts, trends, financials, risk, listing, dividends, valuations] = await Promise.allSettled([
    read<{ data: StockDetail }>(symbol, '', signal, { include_close: 1 }), read<Fundamentals>(symbol, '/fundamentals', signal),
    read<{ periods: FinancialPeriod[] }>(symbol, '/financial-trends', signal, { periods: 20 }), read<{ reports: FinancialReport[] }>(symbol, '/financials', signal, { limit: 40 }),
    read<{ beta_1y: number | null }>(symbol, '/risk-statistics', signal), read<{ listing: { listing_date: string } | null }>(symbol, '/listing', signal),
    read<{ items: Dividend[] }>(symbol, '/dividends', signal, { limit: 40 }),
    read<{ items: Record<string,string|number|null>[] }>(symbol, '/valuation-history', signal, { limit: 360 }),
  ])
  if (signal.aborted) throw new DOMException('页面已离开', 'AbortError')
  if (quote.status !== 'fulfilled' || !quote.value.data?.profile) throw new Error('股票资料暂不可用')
  return { detail: quote.value.data, fundamentals: facts.status === 'fulfilled' ? facts.value : {}, trends: trends.status === 'fulfilled' ? trends.value.periods || [] : [], reports: financials.status === 'fulfilled' ? financials.value.reports || [] : [], beta: risk.status === 'fulfilled' ? risk.value.beta_1y : null, listing: listing.status === 'fulfilled' ? listing.value.listing?.listing_date || null : null, dividends: dividends.status === 'fulfilled' ? dividends.value.items || [] : [], valuations: valuations.status === 'fulfilled' ? valuations.value.items || [] : [] }
}
export const getPageQuote = (symbol: string, signal: AbortSignal) => read<{ data: StockDetail }>(symbol, '', signal, { include_close: 1 })
export const getPageBars = (symbol: string, interval: string, adjust: string, signal: AbortSignal, preview = false, fullDay = false) =>
  read<{ data: StockBarsResult }>(symbol, '/bars', signal, {
    interval, adjust, ...(interval === '1D' ? { range: '全部' } : {}),
    ...(preview && interval === '1m' ? { include_preview: 1, ...(fullDay ? { full_day: 1 } : {}) } : {}),
  })
export const getPageNews = (symbol: string, page: number, signal: AbortSignal) => read<StockNewsPage>(symbol, '/news', signal, { page, page_size: 20 })
export const getPageArticle = (symbol: string, id: string, signal: AbortSignal) => read<{ item: StockNewsItem }>(symbol, `/news/${encodeURIComponent(id)}`, signal)
export const getPageTechnicalRating = (symbol: string, interval: string, signal: AbortSignal) => read<{ rating: StoredRating | null; interval: string }>(symbol, '/technical-rating', signal, { interval, adjust: 'none' })
export const getPageIndicators = (symbol: string, interval: string, signal: AbortSignal) => read<{ items: StoredIndicator[]; as_of: string; interval: string }>(symbol, '/indicators', signal, { interval, adjust: 'none' })
