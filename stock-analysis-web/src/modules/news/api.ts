import { requestRaw } from '../../platform/http'
import { isNewsItem, newsRules } from './news-rules'

export interface DuplicateSourceEntry {
  source: string
  url?: string | null
  published_at?: string | null
}

export interface NewsItem {
  id: string
  title: string
  published_at: string | null
  publisher: string
  url?: string | null
  summary: string | null
  headline_only: boolean
  symbols: { code: string; name: string; logo_url?: string | null }[]
  market?: string
  publication_precision?: 'timestamp' | 'date' | 'unknown'
  duplicate_count?: number
  duplicate_sources?: DuplicateSourceEntry[]
}
export interface NewsPayload {
  source: string
  data_mode: string
  has_more?: boolean
  provider?: string
  as_of: string
  fetched_at?: string
  warning?: string
  items: NewsItem[]
}
export interface NewsRules {
  isNewsPayload: (value: unknown) => value is NewsPayload
  newsActivityCategories: (item: NewsItem) => string[]
  newsMarketCategory: (item: NewsItem) => string
}

// 游标保留字符串，避免大整数文章编号在浏览器被截断。
export async function getNews(signal: AbortSignal, before?: string) {
  const { data } = await requestRaw<NewsPayload>({
    url: before ? '/news/articles' : '/news',
    params: before ? { before: before.replace(/^rss-/, '') } : undefined,
    signal,
  })
  if (!newsRules.isNewsPayload(data)) throw new Error('新闻数据格式异常')
  return { payload: data, rules: newsRules }
}

export async function getNewsArticle(id: string, signal: AbortSignal) {
  if (!/^rss-\d+$/.test(id)) throw new Error('无效新闻编号')
  const { data } = await requestRaw<{ item: NewsItem }>({ url: '/news/articles/' + id.slice(4), signal })
  if (!isNewsItem(data.item) || data.item.id !== id) throw new Error('新闻编号不匹配')
  return data.item
}
