<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { ArrowLeft, ChartCandlestick, ChartLine, X } from '@lucide/vue'
import { Primitive, Toggle, ToggleGroupRoot, ToggleGroupItem } from 'reka-ui'
import '../../styles/typography.css'
import { stockPath, percent } from '../market/site/market-site-api'
import type { RegionQuote } from '../market/region/api'
import { loadHistory, loadQuote, loadNews, newsMarkers, type ChartNews, type DailyBar } from './market-chart-data'
import StockHistoryPane from './StockHistoryPane.vue'

const props = defineProps<{ symbol: string }>()
const bars = shallowRef<DailyBar[]>([])
const news = shallowRef<ChartNews>()
const quote = shallowRef<RegionQuote>()
const name = computed(() => quote.value?.name || news.value?.name || props.symbol.split(':')[1])
const markers = computed(() => newsMarkers(bars.value,news.value?.items ?? []))
const day = ref('')
const filtered = computed(() => news.value?.items.filter(item => !day.value || item.published_at?.startsWith(day.value)))
const newsList = ref<HTMLElement>()
watch(day, value => {
  newsList.value?.scrollTo({ top:0 })
  if (value && matchMedia('(max-width: 1023px)').matches) newsList.value?.parentElement?.scrollIntoView({block:'start'})
})
const range = ref(6)
const line = ref(false)
const average = ref(false)
const loading = ref(true)
const failed = ref(false)
const newsFailure = ref(false)
const hk = props.symbol.startsWith('HKEX:')
const periods = [[1,'1个月'],[3,'3个月'],[6,'6个月'],[12,'1年'],[0,'全部']] as const
let controller: AbortController | undefined

// 历史行情、最新快照和新闻分别加载，任何一个接口失败都不填入演示数据。
function load() {
  controller?.abort()
  controller = new AbortController()
  const {signal} = controller
  loading.value = true
  failed.value = false
  newsFailure.value = false
  day.value = ''
  void loadHistory(props.symbol, signal).then(result => { if (!signal.aborted) bars.value = result })
    .catch(() => { if (!signal.aborted) failed.value = true })
    .finally(() => { if (!signal.aborted) loading.value = false })
  void loadNews(props.symbol, signal).then(result => { if (!signal.aborted) news.value = result })
    .catch(() => { if (!signal.aborted) newsFailure.value = true })
  void loadQuote(props.symbol, signal).then(result => { if (!signal.aborted) quote.value = result })
    .catch(() => { if (!signal.aborted) quote.value = undefined })
}
onMounted(() => {
  document.title = props.symbol + ' 超级图表 — FiReT'
  load()
})
onBeforeUnmount(() => controller?.abort())
</script>
<template>
  <main class="region-view flex min-h-dvh flex-col bg-surface pt-[var(--site-header-height,64px)] font-sans text-ink tabular-nums">
    <div class="flex flex-wrap items-center gap-3 border-0 border-b border-solid border-subtle/20 px-4 py-3">
      <RouterLink :to="{path:'/markets/china/',query:hk?{market:'HKEX'}:{},hash:'#stocks'}" aria-label="返回市场" class="inline-flex"><ArrowLeft :size="20"/></RouterLink>
      <RouterLink :to="stockPath(symbol)" class="text-lg font-semibold">{{ name }}</RouterLink>
      <span class="text-sm text-subtle">{{ symbol }}</span>
      <span v-if="quote?.price != null" class="font-semibold">{{ quote.price.toFixed(hk?3:2) }} {{ quote.currency }}
        <span :class="(quote.change_percent ?? 0) < 0 ? 'text-rise' : 'text-fall'">{{ percent(quote.change_percent) }}</span>
      </span>
      <span v-if="quote?.as_of" class="text-xs text-subtle">延时报价 {{ quote.as_of.slice(0,16).replace('T',' ') }}</span>
    </div>
    <div class="grid min-w-0 flex-1 grid-cols-1 lg:grid-cols-[minmax(0,1fr)_340px]">
      <section class="flex min-w-0 flex-col">
        <div class="flex flex-wrap items-center gap-2 p-3">
          <span class="mr-2 text-sm">日线 · 不复权</span>
          <Primitive v-for="mode in [false,true]" :key="String(mode)" as="button" type="button"
            :aria-label="mode?'面积图':'蜡烛图'" :aria-pressed="mode === line" @click="line=mode"
            class="grid size-9 place-items-center rounded-lg border-0 bg-transparent text-subtle hover:bg-hovered aria-pressed:bg-hovered aria-pressed:text-focus">
            <component :is="mode ? ChartLine : ChartCandlestick" :size="20"/>
          </Primitive>
          <Toggle v-model="average" class="h-9 rounded-lg border-0 bg-transparent px-3 text-sm text-subtle hover:bg-hovered data-[state=on]:bg-hovered data-[state=on]:text-focus">MA 20</Toggle>
          <span v-if="bars.length" class="ml-auto text-xs text-subtle">日线截至 {{ bars.at(-1)?.time }}</span>
        </div>
        <StockHistoryPane v-if="!loading && bars.length" :bars="bars" :markers="markers" :line="line" :average="average" :range="range" @filter="day=$event"/>
        <p v-else role="status" class="grid min-h-80 place-content-center text-subtle">
          {{ loading ? '行情加载中…' : failed ? '日线加载失败' : '暂无历史日线' }}
          <Primitive as="button" v-if="!loading" class="border-0 bg-transparent p-3 text-focus" @click="load">重试</Primitive>
        </p>
        <div class="flex flex-wrap items-center justify-between gap-3 p-3">
          <ToggleGroupRoot type="single" :model-value="range" aria-label="日线范围" @update:model-value="v=>{if(typeof v==='number')range=v}">
            <ToggleGroupItem v-for="[value,label] in periods" :key="value" :value="value"
              class="rounded-lg border-0 bg-transparent px-3 py-2 font-sans text-sm text-subtle hover:bg-hovered data-[state=on]:bg-hovered data-[state=on]:text-ink">{{ label }}</ToggleGroupItem>
          </ToggleGroupRoot>
          <span class="text-xs text-subtle">TradingView Lightweight Charts™ · Copyright © 2025 <a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer">TradingView, Inc.</a></span>
        </div>
      </section>
      <aside class="flex scroll-mt-20 min-w-0 flex-col border-0 border-solid border-subtle/20 lg:border-l">
        <div class="px-4 py-3">
          <div class="flex items-center justify-between">
            <h2 class="text-lg font-semibold">相关新闻</h2>
            <Primitive as="button" v-if="day" class="flex items-center gap-1 rounded-lg border-0 bg-hovered p-2 text-focus" aria-label="清除日期筛选" @click="day=''">{{ day }}<X :size="14"/></Primitive>
          </div>
          <p v-if="news?.items.length" class="pt-2 text-xs leading-5 text-subtle">近 {{ Math.min(news.page_size,news.total) }} 条去重后共 {{ news.items.length }} 篇 · 图中蓝点按发布日期汇总，点击对应日线筛选</p>
        </div>
        <p v-if="!filtered?.length" class="p-4 text-subtle" role="status">{{ newsFailure ? '新闻加载失败' : news ? '暂无相关新闻' : '新闻加载中…' }}
          <Primitive v-if="newsFailure" as="button" class="border-0 bg-transparent text-focus" @click="load">重试</Primitive>
        </p>
        <div ref="newsList" class="overflow-y-auto [scrollbar-width:thin] lg:h-0 lg:grow">
          <RouterLink v-for="item in filtered" :key="item.id" :to="{path:stockPath(symbol)+'/news',query:{article:item.id}}"
            class="block border-0 border-t border-solid border-subtle/15 p-4 hover-row inset-row">
            <span class="text-xs text-subtle">{{ item.published_at?.slice(0,item.publication_precision === 'date' ? 10 : 16).replace('T',' ') }}　{{ item.publisher }}</span>
            <span class="mt-1 block text-sm leading-6 font-medium">{{ item.title }}</span>
          </RouterLink>
        </div>
      </aside>
    </div>
  </main>
</template>
