import { isRemovedIndex } from './index-scope'
import { requestRaw } from '../../platform/http'
import type { IndexSnapshot, IndexMarket, IndexQuoteRow } from './index-quote-model'
import logos from './index-quote-logos.json'

export interface IndexQuote {
  symbol: string; code: string; name: string; market: string; price: number | null; change_percent: number | null; change: number | null;
  high?: number | null; low?: number | null; currency: string; as_of?: string | null; category?: string | null
  market_status?: 'open' | 'break' | 'closed' | null; quote_age_seconds?: number | null
}
export interface IndexQuotesPayload { data: { indices: IndexQuote[] }; as_of?: string | null; data_mode?: string; provider?: string }
export interface IndexBreadth { index_symbol: string; payload: { benchmark_name: string; session_date: string; sample_size: number; universe_size: number; metrics: Record<string, number | null> } }
export async function getIndexBreadth(market: IndexMarket, signal: AbortSignal): Promise<IndexBreadth[]> {
  const { data } = await requestRaw<{ data: IndexBreadth[] }>({ url: '/market/index-breadth', params: { market }, signal, timeout: 15_000 })
  return Array.isArray(data?.data) ? data.data : []
}

// 港股提供商可能同时列出海外基准，不能仅凭 HKEX 命名空间把它们纳入香港指数。
export function isRegionalIndex(quote: Pick<IndexQuote, 'symbol' | 'name'>, market: IndexMarket): boolean {
  if (isRemovedIndex(quote.symbol)) return false
  if (market === 'CN') return /^(?:SSE|SZSE|CSI|CNI|BSE):\d+$/.test(quote.symbol)
  return quote.symbol.startsWith('HKEX:') && /恒生|香港|港股|国企|红筹|H股|AH股|沪港|深港|大湾区|中华|中证|上证|沪深|国证/.test(quote.name)
    && !/标普|道琼斯|纳斯达克|日经|德国|英国|法国|欧洲|美国|韩国|日本|印度|巴西|澳大利亚|新加坡/.test(quote.name)
}
export async function getRegionalIndices(market: IndexMarket, signal: AbortSignal): Promise<IndexQuotesPayload> {
  const { data } = await requestRaw<IndexQuotesPayload>({ url: '/market/indices', params: { market }, signal, timeout: 15_000 })
  if (!Array.isArray(data?.data?.indices)) throw new Error('暂无指数行情')
  return { ...data, data: { indices: data.data.indices.filter(quote => isRegionalIndex(quote, market)) } }
}
export function indexQuoteRow(quote: IndexQuote): IndexQuoteRow {
  const number = (value: number | null | undefined, percent = false, signed = false) => typeof value === 'number' && Number.isFinite(value)
    ? ((percent || signed) && value > 0 ? '+' : '') + value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + (percent ? '%' : '') : '—'
  const tone = (value: number | null | undefined) => value == null ? 'neutral' : value > 0 ? 'positive' : value < 0 ? 'negative' : 'neutral'
  const query = new URLSearchParams({ view: 'index', index_symbol: quote.symbol, index_name: quote.name, index_route: quote.symbol.replace(':', '-') })
  return { symbol: quote.symbol, ticker: quote.code, name: quote.name, logo: (logos as Record<string, string>)[quote.symbol] || '', href: `/symbols/${quote.symbol.replace(':', '-')}/?${query}`, asOf: quote.as_of,
    cells: [{ text: number(quote.price), tone: 'neutral' }, { text: number(quote.change_percent, true), tone: tone(quote.change_percent) }, { text: number(quote.change, false, true), tone: tone(quote.change) }, { text: number(quote.high), tone: 'neutral' }, { text: number(quote.low), tone: 'neutral' }] }
}

// 静态行情快照也走同一个 Axios 客户端，取消、超时和错误均由页面生命周期接管。
export async function getIndexSnapshot(signal: AbortSignal): Promise<IndexSnapshot> {
  const { data } = await requestRaw<IndexSnapshot>({ baseURL: '/', url: '/static/data/markets/indices.json', signal, timeout: 15_000 })
  if (!data || !data.symbols || typeof data.capturedAt !== 'string') throw new Error('指数数据暂不可用')
  return data
}
