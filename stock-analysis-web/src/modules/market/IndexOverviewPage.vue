<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import SiteFooter from '../../layout/SiteFooter.vue'
import FlashNumber from '../../components/FlashNumber.vue'
import SkeletonBlock from '../../components/ui/SkeletonBlock.vue'
import TableSkeletonRows from '../../components/ui/TableSkeletonRows.vue'
import IndexPageHeader from './IndexPageHeader.vue'
import MarketSectionTabs from './MarketSectionTabs.vue'
import ChinaIndexMap from './ChinaIndexMap.vue'
import { getIndexBreadth, getRegionalIndices, indexQuoteRow, type IndexBreadth, type IndexQuote } from './index-quote-api'
import type { IndexMarket } from './index-quote-model'
import { getNews, type NewsItem } from '../news/api'

const route = useRoute(), router = useRouter()
const market = computed<IndexMarket>(() => route.query.market === 'HKEX' ? 'HKEX' : 'CN')
const quotes = reactive<Record<IndexMarket, IndexQuote[]>>({ CN: [], HKEX: [] })
const rows = computed(() => quotes[market.value]), allQuotes = computed(() => [...quotes.CN, ...quotes.HKEX])
const breadth = ref<IndexBreadth[]>([]), news = ref<NewsItem[]>([]), busy = ref(true), breadthBusy = ref(true), newsBusy = ref(true), error = ref('')
const summary = ref<HTMLElement | null>(null), breadthSection = ref<HTMLElement | null>(null), collections = ref<HTMLElement | null>(null), newsSection = ref<HTMLElement | null>(null)
const sections = computed(() => [{ id: 'market-summary', title: '市场摘要', element: summary.value }, { id: 'market-breadth', title: '市场广度', element: breadthSection.value }, { id: 'index-collections', title: '指数集合', element: collections.value }, { id: 'news', title: '新闻', element: newsSection.value }])
const preferred: Record<IndexMarket, string[]> = { CN: ['SSE:000001', 'SZSE:399001', 'SZSE:399106', 'SSE:000852', 'SSE:000002'], HKEX: ['HKEX:HSI', 'HKEX:HSTECH', 'HKEX:HSCEI', 'HKEX:HSCI'] }
const featured = computed(() => { const selected = preferred[market.value].map(symbol => rows.value.find(row => row.symbol === symbol)).filter((row): row is IndexQuote => Boolean(row)); return [...selected, ...rows.value.filter(row => !selected.some(item => item.symbol === row.symbol))].slice(0, 6) })
const abort = new AbortController()
let interval: ReturnType<typeof setInterval> | undefined, loading = false, breadthVersion = 0
const number = (value: number | null | undefined) => value == null ? '—' : value.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
async function loadBreadth() {
  const version = ++breadthVersion
  breadthBusy.value = true
  try { const data = await getIndexBreadth(market.value, abort.signal); if (!abort.signal.aborted && version === breadthVersion) breadth.value = data }
  catch (err) {
    if (version === breadthVersion && !abort.signal.aborted) {
      console.warn('[IndexOverview] Failed to load index breadth:', err)
      breadth.value = []
    }
  } finally {
    if (version === breadthVersion && !abort.signal.aborted) breadthBusy.value = false
  }
}
async function refresh() {
  if (loading || abort.signal.aborted || document.hidden) return
  loading = true; error.value = ''
  const results = await Promise.allSettled((['CN', 'HKEX'] as const).map(async key => { const data = await getRegionalIndices(key, abort.signal); if (!abort.signal.aborted) quotes[key] = data.data.indices }))
  if (abort.signal.aborted) return
  if (results.every(result => result.status === 'rejected')) error.value = '暂时无法加载'
  busy.value = false; loading = false
}
function selectMarket(value: IndexMarket) { void router.replace({ path: route.path, query: value === 'HKEX' ? { market: 'HKEX' } : {} }) }
function onVisible() { if (!document.hidden) void refresh() }
watch(market, () => { breadth.value = []; void loadBreadth() })
onMounted(() => {
  document.title = '市场指数 — FiReT'
  void refresh(); void loadBreadth()
  void getNews(abort.signal)
    .then(data => { if (!abort.signal.aborted) news.value = data.payload.items.slice(0, 6) })
    .catch(err => { if (!abort.signal.aborted) console.warn('[IndexOverview] Failed to load market news:', err) })
    .finally(() => { if (!abort.signal.aborted) newsBusy.value = false })
  interval = setInterval(refresh, 30_000); document.addEventListener('visibilitychange', onVisible)
})
onBeforeUnmount(() => { abort.abort(); if (interval) clearInterval(interval); document.removeEventListener('visibilitychange', onVisible) })
</script>
<template>
  <main class="index-overview-page" data-vue-page="index-overview" :aria-busy="busy">
    <IndexPageHeader mode="overview" :quote-path="`/markets/indices/quotes-${market === 'HKEX' ? 'hk' : 'cn'}/`" />
    <MarketSectionTabs :sections="sections" />
    <section id="market-summary" ref="summary" data-an-section-id="market-summary">
      <h2>市场摘要</h2>
      <div class="io-summary-grid">
        <div class="io-map-card"><h3>指数地图</h3><ChinaIndexMap :quotes="allQuotes" /></div>
        <div class="io-index-card">
          <header class="io-side-heading"><h3>{{ market === 'HKEX' ? '香港指数' : '中国指数' }}</h3><div class="io-markets" role="group" aria-label="指数市场"><button :aria-pressed="market === 'CN'" @click="selectMarket('CN')">大陆</button><button :aria-pressed="market === 'HKEX'" @click="selectMarket('HKEX')">香港</button></div></header>
          <template v-if="busy && !featured.length">
            <div v-for="n in 6" :key="`io-skel-${n}`" class="io-index-row io-index-row--skel" aria-hidden="true">
              <SkeletonBlock circle width="36px" />
              <span class="io-name"><SkeletonBlock width="110px" height="14px" radius="4px" /><SkeletonBlock width="52px" height="22px" radius="6px" /></span>
              <span class="io-values"><SkeletonBlock width="68px" height="14px" radius="4px" /><SkeletonBlock width="48px" height="14px" radius="4px" /></span>
            </div>
          </template>
          <template v-else>
            <RouterLink v-for="quote in featured" :key="quote.symbol" :to="indexQuoteRow(quote).href" class="io-index-row"><img v-if="indexQuoteRow(quote).logo" :src="indexQuoteRow(quote).logo" alt=""><span v-else class="io-logo" aria-hidden="true">指</span><span class="io-name"><span>{{ quote.name }}</span><span class="io-code">{{ quote.code }}</span></span><span class="io-values"><span><FlashNumber :value="quote.price" :text="indexQuoteRow(quote).cells[0]?.text || '—'" :identity="quote.symbol" /><small>点</small></span><span :class="indexQuoteRow(quote).cells[1]?.tone"><FlashNumber :value="quote.change_percent" :text="indexQuoteRow(quote).cells[1]?.text || '—'" :identity="quote.symbol" mode="tint" /></span></span></RouterLink>
          </template>
          <RouterLink class="io-all-link" :to="`/markets/indices/quotes-${market === 'HKEX' ? 'hk' : 'cn'}/`">查看所有{{ market === 'HKEX' ? '香港' : '中国' }}指数 ›</RouterLink>
          <p v-if="error" class="io-empty" role="alert">{{ error }} <button @click="refresh">重试</button></p>
        </div>
      </div>
    </section>
    <section id="market-breadth" ref="breadthSection" data-an-section-id="market-breadth">
      <h2>市场广度</h2>
      <div v-if="breadth.length || breadthBusy" class="io-table-wrap" tabindex="0" role="region" aria-label="指数广度表，可横向滚动">
        <table>
          <thead><tr><th>指数</th><th>上涨</th><th>下跌及平盘</th><th>净上涨</th><th>50日均线上方</th><th>200日均线上方</th></tr></thead>
          <tbody>
            <TableSkeletonRows v-if="breadthBusy && !breadth.length" :columns="6" :rows="4" lead="text" label="正在加载指数市场广度" />
            <tr v-else v-for="item in breadth" :key="item.index_symbol"><td>{{ item.payload.benchmark_name }}</td><td>{{ number(item.payload.metrics.advancers_count) }}</td><td>{{ number(item.payload.metrics.decliners_count) }}</td><td>{{ number(item.payload.metrics.net_advances) }}</td><td>{{ number(item.payload.metrics.pct_above_sma50) }}{{ item.payload.metrics.pct_above_sma50 == null ? '' : '%' }}</td><td>{{ number(item.payload.metrics.pct_above_sma200) }}{{ item.payload.metrics.pct_above_sma200 == null ? '' : '%' }}</td></tr>
          </tbody>
        </table>
      </div>
      <p v-else class="io-empty">暂无统计</p>
    </section>
    <section id="index-collections" ref="collections" data-an-section-id="index-collections"><h2>指数集合</h2><div class="io-collections"><RouterLink to="/markets/indices/quotes-cn/"><strong>中国大陆</strong><span>上证 · 深证 · 中证</span><span aria-hidden="true">↗</span></RouterLink><RouterLink to="/markets/indices/quotes-hk/"><strong>香港</strong><span>恒生 · 国企 · 科技</span><span aria-hidden="true">↗</span></RouterLink></div></section>
    <section id="news" ref="newsSection" data-an-section-id="news">
      <div class="io-section-heading"><h2>新闻</h2><RouterLink to="/news/">更多 ›</RouterLink></div>
      <div v-if="newsBusy && !news.length" class="io-news" role="status" aria-label="正在加载市场新闻">
        <div v-for="n in 6" :key="`news-skel-${n}`" class="io-news-skel">
          <SkeletonBlock width="120px" height="12px" radius="4px" />
          <SkeletonBlock width="100%" height="16px" radius="4px" />
          <SkeletonBlock width="78%" height="16px" radius="4px" />
        </div>
      </div>
      <div v-else-if="news.length" class="io-news"><RouterLink v-for="item in news" :key="item.id" :to="`/news-flow/?article=${encodeURIComponent(item.id)}`"><span>{{ item.publisher }} · {{ item.published_at ? new Date(item.published_at).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Shanghai' }) : '' }}</span><strong>{{ item.title }}</strong></RouterLink></div>
      <p v-else class="io-empty">暂无新闻</p>
    </section>
  </main>
  <SiteFooter />
</template>
<style scoped>

/* 延续参考页的宽容器、居中标题、地图与指数列表比例以及分区字号。 */
.index-overview-page{--index-gutter:20px;padding:calc(var(--site-header-height,64px) + 40px) var(--index-gutter) 64px;min-height:100dvh;box-sizing:border-box;font-family:-apple-system,BlinkMacSystemFont,'Trebuchet MS',Roboto,Ubuntu,sans-serif;background:var(--color-bg-primary,#000);color:var(--color-text-primary,#ddd)}a{color:inherit;text-decoration:none}h2{font-size:28px;font-weight:600;line-height:36px;margin:0 0 24px}h3{font-size:18px;font-weight:600;line-height:24px;margin:0 0 16px}.index-overview-page section{scroll-margin-top:calc(var(--site-header-height,64px) + 93px);margin-bottom:56px}.io-summary-grid{display:grid;grid-template-columns:2fr 1fr;gap:24px;min-width:0}.io-map-card,.io-index-card{padding:16px;border:1px solid #787b8640;border-radius:16px;min-width:0}.io-side-heading{display:flex;justify-content:space-between;gap:12px;align-items:flex-start}.io-markets{display:flex;gap:4px}.io-markets button{padding:3px 8px;border:0;border-radius:6px;background:transparent;color:var(--color-text-secondary);font-family:inherit;font-size:12px;font-weight:400;line-height:18px;cursor:pointer}.io-markets button[aria-pressed=true]{background:color-mix(in srgb,var(--color-text-primary) 12%,var(--color-bg-primary));color:var(--color-text-primary)}.io-index-row{display:grid;grid-template-columns:36px 1fr auto;gap:8px;align-items:center;min-height:76px;border-bottom:1px solid #787b8620}.io-index-row--skel{pointer-events:none}.io-index-row img,.io-logo{width:36px;height:36px;border-radius:50%}.io-logo{display:grid;place-items:center;background:#2962ff;color:#fff;font-size:12px}.io-name{display:flex;flex-direction:column;gap:4px;min-width:0;font-size:14px;line-height:18px}.io-name>span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.io-code{align-self:flex-start;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;padding:0 8px;border-radius:6px;font-size:12px;font-weight:600;line-height:24px;background:color-mix(in srgb,var(--color-text-primary) 10%,var(--color-bg-primary))}.io-values{display:flex;flex-direction:column;gap:6px;align-items:flex-end;font-size:14px;line-height:18px;font-variant-numeric:tabular-nums}.io-values small{font-size:10px;font-weight:400;margin-left:2px}.positive{color:var(--color-up,#f23645)}.negative{color:var(--color-down,#089981)}.io-all-link{display:inline-block;padding-top:16px;font-size:16px;line-height:24px;color:#2962ff}.io-table-wrap{overflow:auto;max-width:100%}table{border-collapse:collapse;width:100%;white-space:nowrap}th,td{padding:0 12px;height:49px;text-align:right;border-bottom:1px solid #787b8630;font-size:14px;line-height:18px}td{font-variant-numeric:tabular-nums}th{height:63px;font-size:12px;color:var(--color-text-secondary);font-weight:400}th:first-child,td:first-child{text-align:left}.io-collections{display:grid;grid-template-columns:1fr 1fr;gap:24px}.io-collections a{display:grid;grid-template-columns:1fr auto;gap:12px;padding:24px;border:1px solid #787b8640;border-radius:16px}.io-collections strong{font-size:24px;font-weight:600;line-height:32px}.io-collections span:nth-child(2){grid-row:2;grid-column:1;color:var(--color-text-secondary);font-size:14px;line-height:18px}.io-collections span:last-child{grid-column:2;grid-row:1/3;align-self:center;font-size:24px}.io-section-heading{display:flex;align-items:center;justify-content:space-between}.io-section-heading a{font-size:14px}.io-news{display:grid;grid-template-columns:repeat(3,1fr);gap:24px}.io-news a,.io-news-skel{padding:16px 0;border-top:1px solid #787b8630}.io-news-skel{display:flex;flex-direction:column;gap:10px}.io-news span{display:block;margin-bottom:10px;font-size:12px;line-height:18px;color:var(--color-text-secondary)}.io-news strong{font-size:16px;font-weight:600;line-height:24px}.io-empty{padding:20px 0;font-size:14px;color:var(--color-text-secondary)}.io-empty button{padding:6px 12px;margin-left:12px;border:1px solid #787b8640;border-radius:6px;background:transparent;color:inherit;cursor:pointer}@media(min-width:1024px){.index-overview-page{--index-gutter:32px}}@media(min-width:1440px){.index-overview-page{--index-gutter:40px}}@media(min-width:1920px){.index-overview-page{--index-gutter:100px}}@media(min-width:2560px){.index-overview-page{--index-gutter:max(100px,calc((100vw - 2360px)/2))}}@media(max-width:900px){.io-summary-grid{grid-template-columns:1fr}}@media(max-width:650px){.io-collections,.io-news{grid-template-columns:1fr}.index-overview-page section{margin-bottom:40px}h2{font-size:24px;line-height:32px}}
</style>
