export interface StockProfile {
  code: string
  symbol: string
  name: string
  market: 'SSE' | 'SZSE' | 'BSE' | 'HKEX'
  exchange: string
  sector: string | null
  industry: string | null
  logo_url?: string | null
  currency: string
}

export interface StockDetail {
  profile: StockProfile
  // 已发布收盘独立于分时报价，不把收盘值补入分钟线。
  published_close?: {price:number; change:number|null; change_percent:number|null; as_of:string; provider?:string; currency:string}
  quote: {
    price: number | null
    change: number | null
    change_percent: number | null
    as_of?: string | null
    market_status?: 'open' | 'break' | 'closed'
    delay_minutes?: number
    open: number | null
    high: number | null
    low: number | null
    volume: number | null
    volume_unit?: 'share'
  }
  fundamentals: Record<string, number | string | null>
}

export interface StockBar {
  time: string | number
  // 分钟源缺失开盘价时保留空值，调用方应禁用蜡烛图。
  open: number | null
  high: number
  low: number
  close: number
  volume: number
  turnover?: number
  average?: number | null
  volume_unit?: 'share'
  currency?: string
  adjust?: 'none' | 'qfq' | 'hfq'
  is_complete?: boolean
}

export interface StockBarsResult {
  symbol: string
  interval: string
  adjust?: 'none' | 'qfq' | 'hfq'
  currency?: string
  market_status?: string
  // 一天视图使用真实交易日和上海时区，未来时间只有横轴留白。
  timezone?: string
  active_session?: { start: string; end: string; label?: string } | null
  session_date?: string
  previous_close?: number | null
  ohlc_available?: boolean
  whitespace?: { time: string | number }[]
  bars: StockBar[]
  // 快照只含成交价和原始时刻，不能替代分钟线的开、高、低、成交量。
  quote_points?: { time:string; value:number }[]
}

export type RatingCode = 'strong_buy' | 'buy' | 'neutral' | 'sell' | 'strong_sell' | 'insufficient'

export interface TechnicalRating {
  period: string
  rating: RatingCode
  score: number | null
  buy_count: number
  neutral_count: number
  sell_count: number
}

export interface TechnicalIndicator {
  name: string
  value: number | null
  signal: RatingCode
  description: string
}

export interface TechnicalIndicators {
  period: string
  oscillators: TechnicalIndicator[]
  moving_averages: TechnicalIndicator[]
}

export interface StockNewsItem {
  publication_precision?: 'timestamp' | 'date' | 'unknown'
  id: string
  title: string
  summary: string
  url: string | null
  publisher: string
  published_at: string | null
  symbols: { code: string; name: string; logo_url?: string | null }[]
  sentiment?: 'positive' | 'neutral' | 'negative' | 'unknown'
}

export interface StockNewsResult {
  name?: string
  items: StockNewsItem[]
  total: number
  page: number
  page_size: number
}

export interface StockSentiment {
  rating: 'positive' | 'neutral' | 'negative' | 'insufficient'
  score: number | null
  positive_count: number
  neutral_count: number
  negative_count: number
  evidence_count: number
}

export interface SentimentTrendPoint {
  time: string
  score: number | null
  positive_count: number
  neutral_count: number
  negative_count: number
}
