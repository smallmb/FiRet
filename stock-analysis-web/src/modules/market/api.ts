import { requestData } from '../../platform/http'
import { mockData } from '../../mocks/demo-data'
import type { MarketMovers, MarketOverview, StockListQuery, StockListResult } from './types'
import type { ApiResponse } from '../../platform/api-types'

export function getMarketOverview(market: 'CN' | 'HKEX' = 'CN'): Promise<ApiResponse<MarketOverview>> {
  return requestData({ method: 'GET', url: '/market/overview', params: { market } }, mockData.marketOverview)
}

export function getMarketMovers(market: 'CN' | 'HKEX' = 'CN'): Promise<ApiResponse<MarketMovers>> {
  return requestData({ method: 'GET', url: '/market/movers', params: { market } }, mockData.marketMovers)
}

export function getStocks(query: StockListQuery = {}): Promise<ApiResponse<StockListResult>> {
  return requestData({ method: 'GET', url: '/stocks', params: query }, mockData.stocks)
}
