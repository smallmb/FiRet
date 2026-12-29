import type { ApiStatus, MockResult } from '../platform/api-types'
import type { MarketMovers, MarketOverview, StockListResult } from '../modules/market/types'
import type { AnalysisJob } from '../modules/stocks/analysis-types'
import type { StockBarsResult, StockDetail, StockNewsResult, StockSentiment, SentimentTrendPoint, TechnicalIndicators, TechnicalRating } from '../modules/stocks/types'

const mockAsOf = '2026-11-02T07:00:00+08:00'

// 此样例取自本地行情快照，只供界面联调，不能代表实时行情或投资建议。
// 校验样例契约，同时保留这些固定报价已知非空的数值类型。
const demoByd = {
  profile: {
    code: '002594',
    symbol: 'SZSE:002594',
    name: '比亚迪',
    market: 'SZSE',
    exchange: '深圳证券交易所',
    sector: '耐用消费品',
    industry: '汽车制造',
    currency: 'CNY',
  },
  quote: {
    price: 83.97,
    change: 2.32,
    change_percent: 2.84,
    open: 81.78,
    high: 84.1,
    low: 81.66,
    volume: 21643562,
  },
  fundamentals: {},
} satisfies StockDetail

const emptyMovers: MarketMovers = { gainers: [], losers: [], active: [] }
const emptyOverview: MarketOverview = {
  indices: [],
  advancing_count: 0,
  declining_count: 0,
  unchanged_count: 0,
  turnover: null,
  currency: 'CNY',
}

function result<T>(data: T | null, status: ApiStatus = 'empty'): MockResult<T> {
  return { data, status, as_of: mockAsOf, error: null }
}

export const mockData = {
  marketOverview: () => result(emptyOverview),
  marketMovers: () => result(emptyMovers),
  stocks: (): MockResult<StockListResult> => result({
    items: [{
      code: demoByd.profile.code,
      symbol: demoByd.profile.symbol,
      name: demoByd.profile.name,
      market: demoByd.profile.market,
      price: demoByd.quote.price,
      change: demoByd.quote.change,
      change_percent: demoByd.quote.change_percent,
      volume: demoByd.quote.volume ?? 0,
      currency: demoByd.profile.currency,
    }],
    total: 1,
    page: 1,
    page_size: 20,
  }, 'success'),
  stock: (code: string) => result(code === demoByd.profile.code || code === demoByd.profile.symbol ? demoByd : null, code === demoByd.profile.code || code === demoByd.profile.symbol ? 'success' : 'empty'),
  bars: (symbol: string, interval: string): MockResult<StockBarsResult> => result({ symbol, interval, bars: [] }, 'insufficient'),
  technicalRating: (period: string): MockResult<TechnicalRating> => result({
    period,
    rating: 'insufficient',
    score: null,
    buy_count: 0,
    neutral_count: 0,
    sell_count: 0,
  }, 'insufficient'),
  indicators: (period: string): MockResult<TechnicalIndicators> => result({ period, oscillators: [], moving_averages: [] }, 'insufficient'),
  news: (): MockResult<StockNewsResult> => result({ items: [], total: 0, page: 1, page_size: 20 }),
  sentiment: (): MockResult<StockSentiment> => result({
    rating: 'insufficient',
    score: null,
    positive_count: 0,
    neutral_count: 0,
    negative_count: 0,
    evidence_count: 0,
  }, 'insufficient'),
  sentimentTrend: (): MockResult<SentimentTrendPoint[]> => result([], 'insufficient'),
  analysisJob: (jobId: string, code: string): MockResult<AnalysisJob> => result({
    job_id: jobId,
    status: 'pending',
    stock_code: code,
    progress: 0,
    report: null,
    error: null,
  }, 'pending'),
}
