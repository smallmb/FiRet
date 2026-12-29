import { requestRaw } from '../../../platform/http'

// 市场总览与分类目录沿用后端原字段，缺值不转换成零或伪造收益。
export interface StockQuote {
  symbol: string; code: string; name: string; currency: string; price: number | null
  change_percent: number | null; volume: number | null; turnover?: number | null
  relative_volume?: number | null; volatility?: number | null; market_cap?: number | null; logo_url?: string | null
  parent_name?: string; industry?: string
  pe_ttm?: number | null; eps_ttm?: number | null; eps_growth_ttm_yoy?: number | null
  dividend_yield_percent?: number | null; sector?: string; analyst_rating?: string
}
export interface MarketGroup {
  sector_id: string; industry_id?: string; source_code?: string; name: string; sector_name?: string; currency?: string
  market_cap: number | null; dividend_yield_percent: number | null; change_percent: number | null
  volume: number | null; stock_count: number; member_count?: number; industry_count?: number
  return_1m?: number | null; [key: `return_${string}`]: number | null | undefined
}
export interface Analysis {
  rankings: Record<string, StockQuote[]>; heatmap_members: StockQuote[]; page_rows: StockQuote[]
  sectors: MarketGroup[]; industries: MarketGroup[]; total: number; limit: number; session_date?: string
}
export interface Breadth {
  metrics: Record<string, number | null>; chart: { time?: string; date?: string; label?: string; highLowPercent?: number; newHigh?: number; newLow?: number }[]
}
export interface MarketNews { id?: string; article_id?: number; title: string; source_name?: string; published_at?: string; canonical_url?: string }
// 与经济详情页共享报告期和频率定义。
export type { MacroMetric as MacroSeries } from '../../economy/economy-model'

// Axios 已配置 /api/v1，所有入口共用取消信号并保留原来的数据契约。
export async function marketData<T>(path: string, params: Record<string, unknown> = {}, signal?: AbortSignal): Promise<T> {
  const response = await requestRaw<{ data: T }>({ url: `/market/${path}`, params, signal, timeout: 45_000 })
  return response.data.data
}
export const number = (value: number | null | undefined) => value == null || !Number.isFinite(value) ? '—' : value.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
export const compact = (value: number | null | undefined) => value == null || !Number.isFinite(value) ? '—' : new Intl.NumberFormat('zh-CN', { notation: 'compact', maximumFractionDigits: 2 }).format(value)
export const percent = (value: number | null | undefined) => value == null || !Number.isFinite(value) ? '—' : `${value > 0 ? '+' : value < 0 ? '−' : ''}${Math.abs(value).toFixed(2)}%`
export const tone = (value: number | null | undefined) => value == null ? '' : value > 0 ? 'positive' : value < 0 ? 'negative' : ''
export const stockPath = (symbol: string) => `/symbols/${symbol.replace(':', '-')}/`
