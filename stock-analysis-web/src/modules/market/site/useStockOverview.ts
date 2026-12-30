import { computed, onBeforeUnmount, onMounted, reactive, watch, type Ref } from 'vue'
import { getRegionalIndices } from '../index-quote-api'
import { queries, type Region, type Snapshot } from '../region/api'
import { getNews } from '../../news/api'
import { collapseDuplicateNews } from '../../news/duplicate-stories'
import { newsMarketCategory } from '../../news/news-rules'
import { resource } from '../region/useRegion'
import { marketData, type Analysis, type MarketGroup } from './market-site-api'
import { sectorRows, type Sector } from './overview-model'

type OverviewSnapshot = Pick<Analysis, 'rankings'> & Snapshot & { sectors: Sector[] }

// 请求独立刷新，慢查询或刷新失败只影响相应区块。
export function useStockOverview(market: Ref<Region>) {
  const store = reactive({
    index: resource(async (region, signal) => {
      const result = await getRegionalIndices(region, signal)
      const target = region === 'CN' ? 'SSE:000001' : 'HKEX:HSI'
      return result.data.indices.filter(q => q.symbol === target)
    }),
    directory: resource((market, signal) => market === 'CN'
      ? marketData<MarketGroup[]>('sectors', { market }, signal) : Promise.resolve([] as MarketGroup[])),
    analysis: resource((market, signal) => marketData<OverviewSnapshot>('analysis',
      { market, limit: 1, include_rankings: true, include_heatmap: false }, signal)),
    breadth: resource(queries.breadth),
    trends: resource(queries.trends),
    calendar: resource(queries.calendar),
    listings: resource(queries.listings),
    // 先按市场与股票关联筛选，再合并同题报道，保留来源和原始发布时间。
    news: resource(async (region, signal) => {
      const { payload } = await getNews(signal)
      const code = region === 'CN' ? 'cn' : 'hk'
      const exchange = region === 'CN' ? /^(SSE|SZSE|BSE):/ : /^HKEX:/
      const items = payload.items.filter(item => {
        if (!['stock','index'].includes(newsMarketCategory(item))) return false
        if (item.symbols.length) return item.symbols.some(s => exchange.test(s.code))
        return item.market === code || (item.market === 'both' &&
          (region === 'CN' ? /A股|沪指|上证|深证|创业板|北交所|沪深|科创板/ : /港股|恒生|恒指/).test(item.title))
      })
      return collapseDuplicateNews(items).slice(0,12)
    }),
  })
  const sectors = computed(() => sectorRows(store.analysis.data?.sectors ?? [], store.directory.data ?? []))
  const all = Object.values(store)
  const live = [store.index, store.analysis, store.trends, store.breadth, store.news]
  const busy = computed(() => all.some(block => block.busy))
  function refresh() {
    if (document.hidden) return
    for (const block of live) void block.refresh(market.value)
    for (const block of [store.directory, store.calendar, store.listings]) {
      if (block.isStale(300_000)) void block.refresh(market.value)
    }
  }
  // 先取消旧市场的请求，避免延迟响应覆盖新市场。
  watch(market, value => {
    document.title = (value === 'CN' ? '中国股票' : '中国香港股票') + '概览 — FiReT'
    for (const block of all) {
      block.clear()
      void block.refresh(value)
    }
  }, { immediate: true })
  let timer: number
  onMounted(() => {
    timer = window.setInterval(refresh, 30_000)
    document.addEventListener('visibilitychange', refresh)
  })
  onBeforeUnmount(() => {
    window.clearInterval(timer)
    document.removeEventListener('visibilitychange', refresh)
    all.forEach(block => block.abort())
  })
  return { store, sectors, busy }
}
