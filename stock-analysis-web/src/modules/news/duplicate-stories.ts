import type { NewsItem } from './api'

export interface DisplayNewsItem extends NewsItem {
  /** 页面内合并的重复报道条数。 */
  duplicate_count?: number
  /** 同一内容的其他媒体来源。 */
  duplicate_publishers?: string[]
}

interface PreparedNewsItem {
  item: DisplayNewsItem
  normalizedTitle: string
  bigrams: Set<string>
  numbers: Set<string>
  publishedAt: number
}

const DUPLICATE_WINDOW_MS = 8 * 60 * 1000
const SOURCE_PREFIX = /^(?:财联社|格隆汇|华尔街见闻|同花顺|东方财富|富途(?:资讯)?|证券时报)\s*(?:\d{1,2}月\d{1,2}(?:日电)?[｜|:：，,]?)?/u

function prepare(item: NewsItem): PreparedNewsItem {
  // 去掉快讯来源前缀、统一常见简称和方向词，降低不同媒体改写标题造成的差异。
  const normalizedTitle = item.title.normalize('NFKC').toLowerCase()
    .replace(SOURCE_PREFIX, '')
    .replace(/中国央行/g, '央行')
    .replace(/人民币|中国/g, '')
    .replace(/日本/g, '日')
    .replace(/国债/g, '债')
    .replace(/香港恒生指数|恒生指数|恒指/g, '恒指')
    .replace(/恒生科技指数|科指/g, '科指')
    .replace(/(?:个)?基点/g, 'bp')
    .replace(/上涨|上升|走高/g, '涨')
    .replace(/下跌|下降|走低/g, '跌')
    .replace(/进行|开展|今日|今天/g, '')
    .replace(/操作利率为\d+(?:\.\d+)?%?/g, '')
    .replace(/[^\p{L}\p{N}.%]+/gu, '')

  const chars = Array.from(normalizedTitle)
  const bigrams = new Set<string>()
  for (let index = 0; index < chars.length - 1; index += 1) {
    bigrams.add(chars[index]! + chars[index + 1]!)
  }

  // 标题里的日期不是事件数字，比较时不把它当作去重锚点。
  const numberText = normalizedTitle.replace(/\d{1,2}月\d{1,2}日/g, '')
  const numbers = new Set(numberText.match(/\d+(?:\.\d+)?/g) || [])
  const backendSources = Array.isArray(item.duplicate_sources) ? item.duplicate_sources : []
  const backendPublishers = [...new Set(backendSources.map(s => s.source).filter(s => s && s !== item.publisher))]
  return {
    item: {
      ...item,
      duplicate_count: item.duplicate_count || backendSources.length || undefined,
      duplicate_publishers: backendPublishers.length ? backendPublishers : undefined,
    },
    normalizedTitle,
    bigrams,
    numbers,
    publishedAt: item.published_at ? Date.parse(item.published_at) : Number.NaN,
  }
}

function isSameStory(left: PreparedNewsItem, right: PreparedNewsItem): boolean {
  // 缺少发布时间时只保留原始记录，避免把不同日期的同名标题误合并。
  if (!Number.isFinite(left.publishedAt) || !Number.isFinite(right.publishedAt)
    || Math.abs(left.publishedAt - right.publishedAt) > DUPLICATE_WINDOW_MS) return false
  if (left.normalizedTitle === right.normalizedTitle) return true

  const shorter = Math.min(left.bigrams.size, right.bigrams.size)
  if (!shorter) return false
  let common = 0
  for (const gram of left.bigrams) if (right.bigrams.has(gram)) common += 1
  const containment = common / shorter
  const dice = (2 * common) / (left.bigrams.size + right.bigrams.size)
  const sharedNumbers = [...left.numbers].filter(value => right.numbers.has(value)).length

  // 有数字的快讯必须共享数字锚点，避免把相邻期限或不同涨跌幅的行情合成一条。
  if (left.numbers.size && right.numbers.size) {
    return sharedNumbers > 0 && containment >= 0.64 && dice >= 0.47
  }
  return containment >= 0.84 && dice >= 0.72
}

function mergeDuplicate(primary: DisplayNewsItem, duplicate: NewsItem): DisplayNewsItem {
  const publishers = new Set(primary.duplicate_publishers || [])
  if (duplicate.publisher !== primary.publisher) publishers.add(duplicate.publisher)
  for (const s of duplicate.duplicate_sources || []) {
    if (s.source && s.source !== primary.publisher) publishers.add(s.source)
  }
  publishers.delete(primary.publisher)

  const mergedSources = [...(primary.duplicate_sources || [])]
  const seenUrls = new Set(mergedSources.map(s => s.url).filter(Boolean))
  if (duplicate.url && !seenUrls.has(duplicate.url)) {
    seenUrls.add(duplicate.url)
    mergedSources.push({ source: duplicate.publisher, url: duplicate.url, published_at: duplicate.published_at })
  }
  for (const s of duplicate.duplicate_sources || []) {
    if (!s.url || !seenUrls.has(s.url)) {
      if (s.url) seenUrls.add(s.url)
      mergedSources.push(s)
    }
  }

  const symbols = new Map(primary.symbols.map(symbol => [symbol.code, symbol]))
  for (const symbol of duplicate.symbols) symbols.set(symbol.code, symbol)
  // 仅合并列表元信息，不能把另一家媒体的摘要或访问权限挂在主稿名下。
  return {
    ...primary,
    symbols: [...symbols.values()],
    duplicate_count: (primary.duplicate_count || 0) + 1 + (duplicate.duplicate_count || 0),
    duplicate_publishers: [...publishers],
    duplicate_sources: mergedSources.length ? mergedSources : primary.duplicate_sources,
  }
}

/** 在筛选后的列表内合并同一时间窗中的同题快讯，并保留媒体来源信息。 */
export function collapseDuplicateNews(items: readonly NewsItem[]): DisplayNewsItem[] {
  const groups: PreparedNewsItem[] = []
  for (const raw of items) {
    const current = prepare(raw)
    const existing = groups.find(group => isSameStory(group, current))
    if (existing) existing.item = mergeDuplicate(existing.item, raw)
    else groups.push(current)
  }
  return groups.map(group => group.item)
}
