export interface MarketIndex {
  code: string
  symbol: string
  name: string
  market: string
  price: number
  change: number
  change_percent: number
  currency: string
}

export interface MarketOverview {
  indices: MarketIndex[]
  advancing_count: number
  declining_count: number
  unchanged_count: number
  turnover: number | null
  currency: string
}

export interface MarketMovers {
  gainers: StockQuote[]
  losers: StockQuote[]
  active: StockQuote[]
}

export interface StockQuote {
  code: string
  symbol: string
  name: string
  market: 'SSE' | 'SZSE' | 'BSE' | 'HKEX'
  price: number
  change: number
  change_percent: number
  volume: number
  volume_unit?: 'share'
  turnover?: number
  as_of?: string | null
  currency: string
}

export interface StockListQuery {
  market?: 'SSE' | 'SZSE' | 'BSE' | 'HKEX'
  sector?: string
  search?: string
  sort?: 'code' | 'name' | 'price' | 'change_percent' | 'volume'
  order?: 'asc' | 'desc'
  page?: number
  page_size?: number
}

export interface StockListResult {
  items: StockQuote[]
  total: number
  page: number
  page_size: number
}
