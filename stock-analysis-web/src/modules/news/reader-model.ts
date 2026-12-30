import type { ReaderNewsItem, ReaderArticle, ArticleSegment } from './reader-types'
export type { ReaderArticle, ArticleParagraph, ArticleSegment } from './reader-types'
import { newsActivityCategories, newsMarketCategory } from './news-rules'

export type FilterKind = 'watchlist' | 'symbol' | 'market' | 'activity' | 'country' | 'source'
export type NewsFilters = Record<FilterKind, string[]>
export const FILTER_NAMES: Record<FilterKind, string> = { watchlist: '自选表', symbol: '商品', market: '市场', activity: '企业活动', country: '国家/地区', source: '提供商' }
export interface FilterOption { value: string; label: string; image?: string; description?: string }

// 链接和正文只接受可显示的数据结构，正文始终由 Vue 节点渲染。
export function safeNewsUrl(value: unknown): string | undefined {
  if (typeof value !== 'string') return
  try { const url = new URL(value); if (['http:', 'https:'].includes(url.protocol)) return url.href } catch { /* 无效原文地址不生成链接。 */ }
}
export function readerArticle(item: ReaderNewsItem): ReaderArticle | undefined {
  const article = item.article
  if (!article || item.headline_only || !safeNewsUrl(article.source_url) || !Number.isFinite(Date.parse(article.captured_at || ''))) return
  const valid = (segments: ArticleSegment[] | undefined) => Array.isArray(segments) && segments.length > 0 && segments.length <= 200 && segments.every(s => s && (
    typeof s.text === 'string' && s.text.length <= 20_000 && (s.href === undefined || Boolean(safeNewsUrl(s.href))) && (s.bold === undefined || typeof s.bold === 'boolean') && (s.italic === undefined || typeof s.italic === 'boolean')
    || typeof s.symbol === 'string' && s.text === undefined && item.symbols.some(symbol => symbol.code === s.symbol)))
  if (!Array.isArray(article.paragraphs) || !article.paragraphs.length || article.paragraphs.length > 200 || !article.paragraphs.every(p => p && (p.type === 'ul'
    ? Array.isArray(p.items) && p.items.length > 0 && p.items.length <= 100 && p.items.every(row => valid(row?.segments))
    : (p.type === undefined || p.type === 'p') && valid(p.segments)))) return
  return { paragraphs: article.paragraphs, copyright: typeof article.copyright === 'string' ? article.copyright.slice(0, 1000) : '', show_source_link: article.show_source_link !== false, is_summary: article.is_summary === true }
}
export function matchesNews(item: ReaderNewsItem, filters: NewsFilters, favorites: string[], sourceCode: (publisher: string) => string): boolean {
  // 多市场来源按关联交易所识别地区，缺少证据时保留未知。
  const countries = item.country ? [item.country] : item.symbols.length
    ? item.symbols.map(s => s.code.startsWith('HKEX:') ? 'hk' : s.code.startsWith('NYSE:') ? 'us' : 'cn')
    : [item.market === 'cn' || item.market === 'hk' ? item.market : 'unknown']
  return (!filters.source.length || filters.source.includes(item.publisher) || filters.source.includes(sourceCode(item.publisher)))
    && (!filters.symbol.length || item.symbols.some(s => filters.symbol.includes(s.code)))
    && (!filters.watchlist.length || item.symbols.some(s => favorites.includes(s.code) || favorites.includes(s.code.split(':')[1] || '')))
    && (!filters.market.length || filters.market.includes(newsMarketCategory(item)))
    && (!filters.activity.length || filters.activity.some(value => newsActivityCategories(item).includes(value)))
    && (!filters.country.length || countries.some(code => filters.country.includes(code) || filters.country.includes('g20') && ['cn', 'us'].includes(code)))
}
export function newsDate(value: string | null | undefined, full = false, dateOnly = false): string {
  if (!value || !Number.isFinite(Date.parse(value))) return '发布时间未知'
  return new Intl.DateTimeFormat('zh-CN', { timeZone: 'Asia/Shanghai', ...(full ? { year: 'numeric' as const } : {}), month: '2-digit', day: '2-digit', ...(dateOnly ? {} : { hour: '2-digit' as const, minute: '2-digit' as const, hour12: false }) }).format(new Date(value))
}

// 段落换行入库时可能被压成空格，只在完整中文句子之间恢复段落。
export function newsParagraphs(summary?:string|null) {
  return (summary ?? '').trim().split(/\r?\n+|(?<=[。！？])\s+(?=\S)/).filter(Boolean)
}

// 仅在标题明确提到关联证券时优先展示主体，其他情况保留全部关联。
// 资讯只提供沪深北和港股的行情跳转，原文仍保留海外公司名称。
export function isDomesticNewsSymbol(code: string) {
  return /^(SSE|SZSE|BSE|HKEX):/.test(code)
}

export function headlineSymbols(item:ReaderNewsItem) {
  const domestic = item.symbols.filter(s => isDomesticNewsSymbol(s.code))
  const matched = domestic.filter(({name})=>{
    const short = name.replace(/-[A-Z]+$/i,'').replace(/(集团|股份|控股)$/,'')
    return short.length>=2 && item.title.includes(short)
  })
  return matched.length ? matched : domestic
}
