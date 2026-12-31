import { getMarketOverview } from '../../modules/market/api'
import { marketData, stockPath, type Analysis, type MarketGroup, type StockQuote } from '../../modules/market/site/market-site-api'
import { getNews, type NewsItem } from '../../modules/news/api'

export type SignalKind = 'index' | 'breadth' | 'sector' | 'stock' | 'news'
export type SignalDirection = 'up' | 'down' | 'flat'

export interface NexusSignalNode {
  id: string
  kind: SignalKind
  line1: string
  line2: string
  relationHint: string
  direction: SignalDirection
  to: string
  relatedIds: string[]
}

export interface RawSignalInputs {
  cnOverview?: {
    indices?: { code?: string; symbol: string; name: string; price: number; change_percent: number }[]
    advancing_count?: number
    declining_count?: number
  } | null
  cnAnalysis?: Pick<Analysis, 'sectors' | 'heatmap_members'> | null
  newsItems?: NewsItem[] | null
}

function formatPrice(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return '—'
  if (value >= 1000) return value.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
  return value.toFixed(2)
}

function formatPct(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return '—'
  const sign = value > 0 ? '+' : value < 0 ? '-' : ''
  return `${sign}${Math.abs(value).toFixed(2)}%`
}

function toDirection(value: number | null | undefined): SignalDirection {
  if (value == null || !Number.isFinite(value) || Math.abs(value) < 0.005) return 'flat'
  return value > 0 ? 'up' : 'down'
}

function shortNewsHeadline(title: string): string {
  const cleaned = title
    .replace(/^【[^】]{1,12}】\s*/, '')
    .replace(/^\[[^\]]{1,12}\]\s*/, '')
    .trim()
  const colonIdx = cleaned.indexOf('：')
  const candidate = colonIdx > 0 && colonIdx <= 10 ? cleaned.slice(0, colonIdx) : cleaned
  return candidate.length > 11 ? `${candidate.slice(0, 10)}…` : candidate
}

function shortTime(iso: string | null | undefined): string {
  if (!iso) return '最新'
  const m = iso.match(/T(\d{2}:\d{2})/)
  return m ? m[1]! : '最新'
}

export function getDefaultNexusSignals(): NexusSignalNode[] {
  return [
    {
      id: 'index-cn',
      kind: 'index',
      line1: '上证综指',
      line2: 'A股核心指数',
      relationHint: '关联：全市场广度 · 热点板块',
      direction: 'flat',
      to: '/markets/china/',
      relatedIds: ['breadth-cn', 'sector-1', 'sector-2'],
    },
    {
      id: 'breadth-cn',
      kind: 'breadth',
      line1: 'A股市场广度',
      line2: '全市场涨跌结构',
      relationHint: '关联：上证综指',
      direction: 'flat',
      to: '/markets/china/',
      relatedIds: ['index-cn'],
    },
    {
      id: 'sector-1',
      kind: 'sector',
      line1: '电子科技',
      line2: '行业资金动向',
      relationHint: '关联：上证综指 · 半导体成分',
      direction: 'up',
      to: '/stocks/sectors?market=CN&sector_id=%E7%94%B5%E5%AD%90%E7%A7%91%E6%8A%80',
      relatedIds: ['index-cn', 'stock-1'],
    },
    {
      id: 'stock-1',
      kind: 'stock',
      line1: '宁德时代',
      line2: '核心权重标的',
      relationHint: '所属板块：电子科技',
      direction: 'up',
      to: '/symbols/SZSE-300750',
      relatedIds: ['sector-1', 'news-1'],
    },
    {
      id: 'sector-2',
      kind: 'sector',
      line1: '制造业',
      line2: '板块景气跟踪',
      relationHint: '关联：上证综指 · 龙头标的',
      direction: 'up',
      to: '/stocks/sectors?market=CN&sector_id=%E5%88%B6%E9%80%A0%E4%B8%9A',
      relatedIds: ['index-cn', 'stock-2'],
    },
    {
      id: 'stock-2',
      kind: 'stock',
      line1: '比亚迪',
      line2: '多周期信号',
      relationHint: '所属板块：制造业',
      direction: 'flat',
      to: '/symbols/SZSE-002594',
      relatedIds: ['sector-2'],
    },
    {
      id: 'news-1',
      kind: 'news',
      line1: '多源快讯聚合',
      line2: '实时事件共振',
      relationHint: '关联：市场热点与个股',
      direction: 'flat',
      to: '/news/',
      relatedIds: ['index-cn', 'stock-1'],
    },
  ]
}

function pickSectorPairs(
  sectors: MarketGroup[],
  members: StockQuote[],
): { sector: MarketGroup; stock: StockQuote }[] {
  const validSectors = sectors.filter(s => s?.name && s.change_percent != null)
  // 按涨跌幅绝对值排序，突出当日最具信号感的活跃板块
  const sortedSectors = [...validSectors].sort(
    (a, b) => Math.abs(b.change_percent ?? 0) - Math.abs(a.change_percent ?? 0),
  )

  const usedSymbols = new Set<string>()
  const pairs: { sector: MarketGroup; stock: StockQuote }[] = []

  // 第一轮：优先挑选在 heatmap_members 中有真实对应成分股的板块，构建真实「板块 ↔ 公司」关联
  for (const sector of sortedSectors) {
    if (pairs.length >= 2) break
    const matched = members.find(
      m => m.sector === sector.name && m.symbol && m.name && !usedSymbols.has(m.symbol),
    )
    if (matched) {
      usedSymbols.add(matched.symbol)
      pairs.push({ sector, stock: matched })
    }
  }

  // 第二轮：如果匹配不足 2 组，则按板块名反查或取其余高市值代表股补齐
  for (const member of members) {
    if (pairs.length >= 2) break
    if (!member.symbol || !member.name || !member.sector || usedSymbols.has(member.symbol)) continue
    if (pairs.some(p => p.sector.name === member.sector)) continue
    const sectorObj = validSectors.find(s => s.name === member.sector) ?? {
      sector_id: member.sector,
      name: member.sector,
      market_cap: member.market_cap ?? null,
      dividend_yield_percent: null,
      change_percent: member.change_percent ?? null,
      volume: null,
      stock_count: 0,
    }
    usedSymbols.add(member.symbol)
    pairs.push({ sector: sectorObj, stock: member })
  }

  return pairs
}

export function buildNexusSignals(inputs: RawSignalInputs): NexusSignalNode[] {
  const fallback = getDefaultNexusSignals()
  const nodes: NexusSignalNode[] = []

  // 1. 核心指数（上证综指）
  const cnIndices = inputs.cnOverview?.indices ?? []
  const shIndex = cnIndices.find(i => i.code === '000001' || i.symbol === 'SSE:000001') ?? cnIndices[0]
  if (shIndex && Number.isFinite(shIndex.price)) {
    nodes.push({
      id: 'index-cn',
      kind: 'index',
      line1: shIndex.name.replace('综合指数', '综指'),
      line2: `${formatPrice(shIndex.price)} · ${formatPct(shIndex.change_percent)}`,
      relationHint: '核心指数 · 联动广度与板块',
      direction: toDirection(shIndex.change_percent),
      to: '/markets/china/',
      relatedIds: ['breadth-cn', 'sector-1', 'sector-2'],
    })
  } else {
    nodes.push(fallback[0]!)
  }

  // 2. 全市场广度
  const adv = inputs.cnOverview?.advancing_count
  const dec = inputs.cnOverview?.declining_count
  if (typeof adv === 'number' && typeof dec === 'number' && adv + dec > 0) {
    nodes.push({
      id: 'breadth-cn',
      kind: 'breadth',
      line1: 'A股市场广度',
      line2: `涨 ${adv.toLocaleString('zh-CN')} · 跌 ${dec.toLocaleString('zh-CN')}`,
      relationHint: `关联：${nodes[0]!.line1}`,
      direction: adv > dec ? 'up' : adv < dec ? 'down' : 'flat',
      to: '/markets/china/',
      relatedIds: ['index-cn'],
    })
  } else {
    nodes.push(fallback[1]!)
  }

  // 3 & 4, 5 & 6: 两组真实的「板块 ↔ 成分公司」联动节点
  const pairs = pickSectorPairs(
    inputs.cnAnalysis?.sectors ?? [],
    inputs.cnAnalysis?.heatmap_members ?? [],
  )

  for (let i = 0; i < 2; i++) {
    const pair = pairs[i]
    const sectorId = `sector-${i + 1}`
    const stockId = `stock-${i + 1}`
    if (pair) {
      const { sector, stock } = pair
      const countText = sector.stock_count ? ` · ${sector.stock_count}只` : ''
      nodes.push({
        id: sectorId,
        kind: 'sector',
        line1: sector.name,
        line2: `板块 ${formatPct(sector.change_percent)}${countText}`,
        relationHint: `关联：${nodes[0]!.line1} ↔ ${stock.name}`,
        direction: toDirection(sector.change_percent),
        to: `/stocks/sectors?market=CN&sector_id=${encodeURIComponent(sector.name)}`,
        relatedIds: ['index-cn', stockId],
      })
      const subIndustry = stock.industry ? `${sector.name} · ${stock.industry}` : `所属板块：${sector.name}`
      nodes.push({
        id: stockId,
        kind: 'stock',
        line1: stock.name,
        line2: `${formatPrice(stock.price)} · ${formatPct(stock.change_percent)}`,
        relationHint: subIndustry,
        direction: toDirection(stock.change_percent),
        to: stockPath(stock.symbol),
        relatedIds: [sectorId],
      })
    } else {
      nodes.push(fallback[2 + i * 2]!)
      nodes.push(fallback[3 + i * 2]!)
    }
  }

  // 7. 实时快讯节点（优先匹配与上述公司或板块相关的新闻，其次取带股票关联的最新快讯）
  const newsItems = inputs.newsItems ?? []
  const stockNames = [nodes[3]?.line1, nodes[5]?.line1].filter(Boolean) as string[]
  const matchedNews =
    newsItems.find(item =>
      item.symbols?.some(s => stockNames.includes(s.name))
      || stockNames.some(name => item.title?.includes(name)),
    )
    ?? newsItems.find(item => item.symbols && item.symbols.length > 0)
    ?? newsItems[0]

  if (matchedNews?.title) {
    const linkedStockIndex = stockNames.findIndex(
      name => matchedNews.symbols?.some(s => s.name === name) || matchedNews.title.includes(name),
    )
    const primaryRelated = linkedStockIndex === 0 ? 'stock-1' : linkedStockIndex === 1 ? 'stock-2' : 'index-cn'
    const firstSym = matchedNews.symbols?.[0]
    const symHint = firstSym ? `关联：${firstSym.name}` : `来源：${matchedNews.publisher || '财经快讯'}`
    const newsMeta = `${matchedNews.publisher?.replace(/快讯$/, '') || '快讯'} · ${shortTime(matchedNews.published_at)}`
    const newsNode: NexusSignalNode = {
      id: 'news-1',
      kind: 'news',
      line1: shortNewsHeadline(matchedNews.title),
      line2: newsMeta,
      relationHint: symHint,
      direction: 'flat',
      to: '/news/',
      relatedIds: primaryRelated === 'index-cn' ? ['index-cn', 'sector-1'] : [primaryRelated, 'index-cn'],
    }
    nodes.push(newsNode)
    // 双向补全被关联节点的 relatedIds，保证悬停任意一端都能高亮整条链路
    for (const relId of newsNode.relatedIds) {
      const target = nodes.find(n => n.id === relId)
      if (target && !target.relatedIds.includes('news-1')) {
        target.relatedIds.push('news-1')
      }
    }
  } else {
    nodes.push(fallback[6]!)
  }

  return nodes
}

export async function fetchNexusSignals(signal?: AbortSignal): Promise<NexusSignalNode[]> {
  const [overviewRes, analysisRes, newsRes] = await Promise.allSettled([
    getMarketOverview('CN'),
    marketData<Analysis>('analysis', { market: 'CN', limit: 8 }, signal),
    signal ? getNews(signal) : getNews(new AbortController().signal),
  ])

  const cnOverview = overviewRes.status === 'fulfilled' ? overviewRes.value.data : null
  const cnAnalysis = analysisRes.status === 'fulfilled' ? analysisRes.value : null
  const newsItems = newsRes.status === 'fulfilled' ? newsRes.value.payload.items : null

  return buildNexusSignals({ cnOverview, cnAnalysis, newsItems })
}
