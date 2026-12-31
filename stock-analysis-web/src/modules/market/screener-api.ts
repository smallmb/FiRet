import { requestData } from '../../platform/http'
import type { ApiResponse } from '../../platform/api-types'

// 筛选器保留来源指标键名、报告期和货币，不在前端重新计算财务结果。
export interface ScreenerStock {
  symbol: string
  code: string
  name: string
  currency: string
  price: number | null
  change_percent: number | null
  volume: number | null
  market_cap: number | null
  pe_ttm: number | null
  pb: number | null
  ps_ttm: number | null
  sector: string | null
  logo_url?: string | null
  report_period?: string | null
  metrics?: Record<string, string | number | null>
}

export interface ScreenerQuery {
  market?: 'CN' | 'HKEX'
  rank: string
  category: string
  search?: string
  sector?: string
  pe_max?: number
  dividend_min?: number
  market_cap_min?: number
  page: number
  page_size: number
  sort: string
  order: 'asc' | 'desc'
}

export interface ScreenerResult {
  items: ScreenerStock[]
  available_sectors?: string[]
  total: number
  page: number
  has_more: boolean
  rank_available?: boolean
  rank_notice?: string
  snapshot?: {
    session_date: string
    quote_as_of: string | null
    snapshot_mode: string
    snapshot_stale: boolean
    ranked_count: number
    universe_count: number
    is_partial: boolean
  }
}

// 使用已有 Axios 通道，并保留完整来源元数据；测试模式也不伪造行情。
export function getStockScreener(query: ScreenerQuery, signal?: AbortSignal): Promise<ApiResponse<ScreenerResult>> {
  return requestData<ScreenerResult>({ method: 'GET', url: '/market/stocks/screener', params: query, signal, timeout: 80_000 },
    () => ({ data: null, status: 'empty' }))
}

export function getScreenerLogo(symbol: string, signal?: AbortSignal) {
  return requestData<{ logo_url?: string; prewarming?: boolean }>({
    method: 'GET', url: `/stocks/${encodeURIComponent(symbol)}/logo`, signal, timeout: 8_000,
  }, () => ({ data: null, status: 'empty' }))
}
