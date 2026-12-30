<script lang="ts">
import type { IndexMarket, IndexQuoteRow } from './index-quote-model'

// 按大陆/香港分别保留最近一次指数行情表，来回切换地区时秒出旧快照并后台刷新。
const indexQuotesCache: Partial<Record<IndexMarket, { rows: IndexQuoteRow[]; time: string }>> = {}
</script>

<script setup lang="ts">

import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import SiteFooter from '../../layout/SiteFooter.vue'
import FlashNumber from '../../components/FlashNumber.vue'
import TableSkeletonRows from '../../components/ui/TableSkeletonRows.vue'
import IndexPageHeader from './IndexPageHeader.vue'
import commonStyles from '../../layout/common-styles.json'
import pageStyles from './index-quote-styles.json'
import { getIndexSnapshot, getRegionalIndices, indexQuoteRow } from './index-quote-api'
import { INDEX_COLUMNS, INDEX_REGIONS, INDEX_VIEWS, PERFORMANCE_COLUMNS, TECHNICAL_COLUMNS, indexMetric, quoteSortValue, sortIndexRows, type IndexSnapshot, type IndexView } from './index-quote-model'

const route = useRoute()
const region = computed(() => String(route.params.region || 'cn'))
const market = computed<IndexMarket>(() => region.value === 'hk' ? 'HKEX' : 'CN')
const initialCached = indexQuotesCache[market.value]
const quoteRows = ref<IndexQuoteRow[]>(initialCached ? [...initialCached.rows] : []), quoteBusy = ref(!initialCached), quoteError = ref(''), quoteTime = ref(initialCached?.time || '')
const page = computed(() => ({ title: region.value === 'hk' ? '香港指数' : '中国大陆指数', columns: INDEX_COLUMNS, rows: quoteRows.value }))
const stylesheets = pageStyles.filter(href => !commonStyles.includes(href))
const view = ref<IndexView>('overview')
const sortField = ref(''), ascending = ref(true)
const snapshot = ref<IndexSnapshot>(), busy = ref(false), error = ref('')
const scrollWrap = ref<HTMLElement>()
const abort = new AbortController()
let request = 0
let quoteRequest = 0, quoteAbort: AbortController | undefined, quoteTimer: ReturnType<typeof setInterval> | undefined

const columns = computed(() => view.value === 'overview' ? page.value.columns.slice(1) : view.value === 'performance' ? PERFORMANCE_COLUMNS : TECHNICAL_COLUMNS)
const rows = computed(() => sortField.value ? sortIndexRows(page.value.rows, row => {
  if (sortField.value === 'symbol') return row.ticker
  const index = columns.value.findIndex(c => c.field === sortField.value)
  if (sortField.value.startsWith('Recommend.')) return snapshot.value?.symbols[row.symbol]?.[sortField.value] ?? null
  return view.value === 'overview' ? quoteSortValue(row.cells[index]?.text) : snapshot.value?.symbols[row.symbol]?.[sortField.value] ?? null
}, ascending.value) : page.value.rows)
const tableBusy = computed(() => quoteBusy.value || (view.value !== 'overview' && busy.value))
const sourceTitle = computed(() => {
  const time = view.value === 'overview' ? quoteTime.value : snapshot.value?.capturedAt
  const format = (value: string) => new Date(value).toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false })
  const quoteDate = time ? format(time) : '时间未提供'
  return view.value === 'overview' && snapshot.value ? `行情：${quoteDate}；历史技术指标：${format(snapshot.value.capturedAt)}` : quoteDate
})

async function loadQuotes(silent = false) {
  const id = ++quoteRequest
  const targetMarket = market.value
  const cached = indexQuotesCache[targetMarket]
  quoteAbort?.abort(); quoteAbort = new AbortController()
  if (!silent) {
    quoteError.value = ''
    if (cached) {
      quoteRows.value = [...cached.rows]
      quoteTime.value = cached.time
      quoteBusy.value = true
    } else {
      quoteRows.value = []
      quoteBusy.value = true
    }
  }
  try {
    const data = await getRegionalIndices(targetMarket, quoteAbort.signal)
    if (id !== quoteRequest || abort.signal.aborted) return
    const mapped = data.data.indices.map(indexQuoteRow)
    quoteRows.value = mapped; quoteTime.value = data.as_of || ''; quoteError.value = ''
    indexQuotesCache[targetMarket] = { rows: mapped, time: quoteTime.value }
  } catch (err) {
    if (id === quoteRequest && !abort.signal.aborted && !quoteAbort.signal.aborted) {
      console.warn('[IndexQuotes] Failed to load index quotes:', err)
      if (!silent && !quoteRows.value.length) quoteError.value = '暂时无法加载'
    }
  }
  finally { if (id === quoteRequest && !abort.signal.aborted && !silent) quoteBusy.value = false }
}
function pollQuotes() { if (!document.hidden && view.value === 'overview' && !quoteBusy.value) void loadQuotes(true) }
function numericCell(text: string): number | null { const parsed = quoteSortValue(text); return typeof parsed === 'number' ? parsed : null }

function cell(row: IndexQuoteRow, index: number) {
  if (columns.value[index]?.field === 'Recommend.All') return indexMetric(snapshot.value?.symbols[row.symbol]?.['Recommend.All'], 'Recommend.All', 'technicals')
  return view.value === 'overview' ? row.cells[index] || { text: '—', tone: 'neutral' } : indexMetric(snapshot.value?.symbols[row.symbol]?.[columns.value[index]!.field], columns.value[index]!.field, view.value)
}
function sort(field: string) { ascending.value = sortField.value === field ? !ascending.value : false; sortField.value = field }

function ariaSort(field: string): 'ascending' | 'descending' | 'none' { return sortField.value !== field ? 'none' : ascending.value ? 'ascending' : 'descending' }
async function load() {
  if (busy.value || abort.signal.aborted) return
  const id = ++request
  busy.value = true; error.value = ''
  try { const data = await getIndexSnapshot(abort.signal); if (id === request && !abort.signal.aborted) snapshot.value = data }
  catch (err) {
    if (!abort.signal.aborted) {
      console.warn('[IndexQuotes] Failed to load index snapshot:', err)
      error.value = '加载失败'
    }
  }
  finally { if (!abort.signal.aborted && id === request) busy.value = false }
}
async function selectView(value: IndexView) {
  view.value = value; sortField.value = ''; error.value = ''
  if (value !== 'overview' && !snapshot.value) void load()
  await nextTick(); if (scrollWrap.value) scrollWrap.value.scrollLeft = 0
}
function tabKey(event: KeyboardEvent, index: number) {
  const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0
  if (!step && !['Home', 'End'].includes(event.key)) return
  event.preventDefault()
  const next = event.key === 'Home' ? 0 : event.key === 'End' ? INDEX_VIEWS.length - 1 : (index + step + INDEX_VIEWS.length) % INDEX_VIEWS.length
  void selectView(INDEX_VIEWS[next]![0])
  const target = (event.currentTarget as HTMLElement).parentElement?.children[next] as HTMLElement | undefined
  target?.focus({ preventScroll: true })
}
watch(region, () => { view.value = 'overview'; sortField.value = ''; document.title = page.value.title + ' — FiReT'; void loadQuotes(); if (!snapshot.value) void load(); void nextTick().then(() => { if (scrollWrap.value) scrollWrap.value.scrollLeft = 0 }) }, { immediate: true })
onMounted(() => { quoteTimer = setInterval(pollQuotes, 20_000); document.addEventListener('visibilitychange', pollQuotes) })
onBeforeUnmount(() => { request++; quoteRequest++; quoteAbort?.abort(); abort.abort(); if (quoteTimer) clearInterval(quoteTimer); document.removeEventListener('visibilitychange', pollQuotes) })
</script>

<template>
  <link v-for="href in stylesheets" :key="href" rel="stylesheet" :href="href">
  <main id="tv-content" class="tv-content index-quotes-page" data-vue-page="index-quotes" :aria-busy="tableBusy">
    <IndexPageHeader mode="quotes" :region-label="INDEX_REGIONS.find(([key]) => key === region)?.[1]" :quote-path="`/markets/indices/quotes-${region}/`" />
    <nav class="iq-regions" aria-label="指数地区"><RouterLink v-for="[key, label] in INDEX_REGIONS" :key="key" :to="`/markets/indices/quotes-${key}/`" :aria-current="key === region ? 'page' : undefined" :class="{ active: key === region }">{{ label }}</RouterLink></nav>
    <div class="iq-region-heading"><h1>{{ page.title }}</h1><button :data-cursor-hint="sourceTitle" :aria-description="sourceTitle" class="iq-info" type="button" aria-label="行情时间信息">ⓘ</button></div>
    <div class="columnSetWrapper-qZiFS062 iq-views" role="tablist" aria-label="指数数据列"><button v-for="([key, label], index) in INDEX_VIEWS" :id="key" :key="key" type="button" role="tab" class="squareTabButton-RKKTRhZ6 small-RKKTRhZ6" :class="{ 'selected-RKKTRhZ6': view === key }" :aria-selected="view === key" aria-controls="index-quote-table" :tabindex="view === key ? 0 : -1" @click="selectView(key)" @keydown="tabKey($event, index)">{{ label }}</button></div>
    <div v-if="error && view !== 'overview'" class="iq-state" role="alert">{{ error }}<button @click="load">重试</button></div>
    <div v-if="quoteError" class="iq-state" role="alert">{{ quoteError }}<button @click="loadQuotes(false)">重试</button></div>
    <div ref="scrollWrap" class="scrollWrap-F_MkGfxD iq-table-scroll" tabindex="0" role="region" aria-label="指数行情表，可左右滚动">
      <div v-if="tableBusy && rows.length" class="firet-loading-bar iq-progress" aria-hidden="true" />
      <table id="index-quote-table" class="table-hnkhljHP" :style="{ minWidth: `${Math.max(760, 220 + columns.length * 110)}px` }" :aria-busy="tableBusy">
        <colgroup><col class="iq-symbol-col"><col v-for="col in columns" :key="col.field"></colgroup>
        <thead class="tableHead-AeXj6bpQ"><tr class="row-KELY08jD"><th class="iq-symbol-head" tabindex="0" :aria-sort="ariaSort('symbol')" @click="sort('symbol')" @keydown.enter.prevent="sort('symbol')" @keydown.space.prevent="sort('symbol')">商品代码 <span aria-hidden="true">{{ sortField === 'symbol' ? ascending ? '↑' : '↓' : '' }}</span></th><th v-for="col in columns" :key="col.field" tabindex="0" :aria-sort="ariaSort(col.field)" @click="sort(col.field)" @keydown.enter.prevent="sort(col.field)" @keydown.space.prevent="sort(col.field)">{{ col.label }} <span aria-hidden="true">{{ sortField === col.field ? ascending ? '↑' : '↓' : '' }}</span></th></tr></thead>
        <tbody :class="{ 'firet-stale-surface': tableBusy && rows.length }">
          <TableSkeletonRows
            v-if="tableBusy && !rows.length"
            :columns="columns.length + 1"
            :rows="10"
            row-class="row-KELY08jD listRow"
            cell-class="cell-gfYX44Hu right-gfYX44Hu"
            first-cell-class="left-gfYX44Hu cell-fixed-gRRvTZHP onscroll-shadow iq-symbol"
            label="正在加载指数行情"
          />
          <template v-else-if="rows.length">
            <tr v-for="row in rows" :key="row.symbol" class="row-KELY08jD listRow" :data-rowkey="row.symbol"><td class="cell-gfYX44Hu left-gfYX44Hu cell-fixed-gRRvTZHP onscroll-shadow iq-symbol"><span class="tickerCell-t7nCkzMw"><img v-if="row.logo" :src="row.logo" class="logo-VCNKubWq xsmall-VCNKubWq tickerLogo-t7nCkzMw" alt=""><span v-else class="iq-symbol-mark" aria-hidden="true">指</span><RouterLink class="tickerNameBox-t7nCkzMw tickerName-t7nCkzMw" :to="row.href">{{ row.ticker }}</RouterLink><RouterLink class="tickerDescription-WjYk5eOQ interactiveTickerDescription-WjYk5eOQ" :to="row.href">{{ row.name }}</RouterLink></span></td><td v-for="(col, index) in columns" :key="col.field" class="cell-gfYX44Hu right-gfYX44Hu" :class="`iq-${cell(row, index).tone}`"><span v-if="col.field.startsWith('Recommend.') && cell(row, index).text !== '—'" class="iq-rating"><svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path v-if="cell(row, index).tone === 'neutral'" d="M3 6h10M3 10h10"/><path v-else :d="cell(row, index).tone === 'positive' ? 'm4 10 4-4 4 4' : 'm4 6 4 4 4-4'"/></svg>{{ cell(row, index).text }}</span><FlashNumber v-else-if="view === 'overview' && (col.field === 'close' || col.field === 'change' || col.field === 'change_abs')" :value="numericCell(cell(row, index).text)" :text="cell(row, index).text" :identity="`${row.symbol}:${col.field}`" :mode="col.field === 'close' ? 'digits' : 'tint'" /><template v-else>{{ cell(row, index).text }}</template></td></tr>
          </template>
          <tr v-else class="row-KELY08jD"><td :colspan="columns.length + 1" class="iq-empty-cell" role="status">暂无指数数据</td></tr>
        </tbody>
      </table>
    </div>
  </main>
  <SiteFooter />
</template>

<style scoped>

/* 保留参考页的字体系统、分区顺序、固定代码列及表格密度。 */
.index-quotes-page{--index-gutter:20px;padding:calc(var(--site-header-height,64px) + 40px) var(--index-gutter) 64px;min-height:100dvh;box-sizing:border-box;font-family:-apple-system,BlinkMacSystemFont,'Trebuchet MS',Roboto,Ubuntu,sans-serif;color:var(--color-text-primary,#ddd);background:var(--color-bg-primary,#000)}
.iq-regions{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;white-space:nowrap;margin:0 0 24px}.iq-regions a{display:flex;align-items:center;height:34px;box-sizing:border-box;padding:0 15px;border-radius:17px;font-size:16px;font-weight:400;line-height:24px;color:inherit;text-decoration:none;background:color-mix(in srgb,var(--color-text-primary) 12%,var(--color-bg-primary))}.iq-regions a.active{background:var(--color-text-primary);color:var(--color-bg-primary)}
.iq-region-heading{display:flex;align-items:center;gap:16px;margin-bottom:32px}.iq-region-heading h1{font-size:28px;line-height:36px;font-weight:600;margin:0}.iq-info{margin-left:auto;border:0;background:none;color:var(--color-text-secondary,#787b86);font-size:16px;cursor:help}.iq-views{display:flex;gap:8px;margin-bottom:12px}.iq-views button{height:34px;box-sizing:border-box;padding:0 12px;border:0;border-radius:6px;background:transparent;color:var(--color-text-secondary,#787b86);font-family:inherit;font-size:16px;font-weight:400;line-height:24px;cursor:pointer}.iq-views button[aria-selected=true]{font-weight:600;color:var(--color-text-primary);background:color-mix(in srgb,var(--color-text-primary) 12%,var(--color-bg-primary))}
.iq-table-scroll{position:relative;overflow:auto;max-width:100%;overscroll-behavior-inline:contain}.iq-progress{position:sticky;top:0;left:0;z-index:3}.table-hnkhljHP{width:100%;table-layout:fixed;border-collapse:collapse;white-space:nowrap;background:var(--color-bg-primary)}.iq-symbol-col{width:35%}.table-hnkhljHP .row-KELY08jD{background:transparent}.table-hnkhljHP thead tr{height:63px}.table-hnkhljHP tbody tr{height:49px}.table-hnkhljHP th{padding:0 12px;text-align:right;font-size:12px;font-weight:400;line-height:18px;color:var(--color-text-secondary);cursor:pointer;border-bottom:1px solid #787b8640}.table-hnkhljHP td{padding:0 12px;font-size:14px;font-weight:400;line-height:18px;font-variant-numeric:tabular-nums;border-bottom:1px solid #787b8620;background:var(--color-bg-primary)}.table-hnkhljHP th:first-child,.table-hnkhljHP td:first-child{text-align:left;position:sticky;left:0;z-index:1;background:var(--color-bg-primary);padding-left:20px}.table-hnkhljHP tbody tr:hover td{background:color-mix(in srgb,var(--color-text-primary) 5%,var(--color-bg-primary))}.table-hnkhljHP th:focus-visible,.iq-table-scroll:focus-visible{outline:2px solid #2962ff;outline-offset:-2px}
.iq-symbol .tickerCell-t7nCkzMw{display:grid;grid-template-columns:24px max-content minmax(0,1fr);gap:12px;align-items:center}.iq-symbol img,.iq-symbol-mark{width:24px;height:24px;border-radius:50%;grid-column:1}.iq-symbol-mark{display:grid;place-items:center;font-size:11px;background:#2962ff;color:#fff}.iq-symbol a{color:inherit;text-decoration:none}.iq-symbol .tickerName-t7nCkzMw{width:max-content;max-width:none;font-size:12px;font-weight:600;line-height:24px;padding:0 8px;border-radius:6px;background:color-mix(in srgb,var(--color-text-primary) 10%,var(--color-bg-primary));white-space:nowrap;overflow:visible;text-overflow:clip}.iq-symbol .tickerDescription-WjYk5eOQ{font-size:14px;font-weight:400;line-height:18px;overflow:hidden;text-overflow:ellipsis;max-width:100%}.iq-rating{display:inline-flex;align-items:center;gap:4px}.iq-rating svg{fill:none;stroke:currentColor;stroke-width:1}.iq-positive{color:var(--color-up,#f23645)}.iq-negative{color:var(--color-down,#089981)}.iq-state{display:flex;gap:12px;align-items:center;padding:12px 0;font-size:14px;color:var(--color-text-secondary)}.iq-state button{border:1px solid #787b8640;border-radius:6px;padding:6px 12px;background:transparent;color:inherit;cursor:pointer}.iq-empty-cell{text-align:center!important;height:140px;color:var(--color-text-secondary)}
@media(min-width:1024px){.index-quotes-page{--index-gutter:32px}}@media(min-width:1440px){.index-quotes-page{--index-gutter:40px}}@media(min-width:1920px){.index-quotes-page{--index-gutter:100px}}@media(min-width:2560px){.index-quotes-page{--index-gutter:max(100px,calc((100vw - 2360px)/2))}}@media(max-width:600px){.iq-symbol-col{width:185px}.iq-symbol .tickerCell-t7nCkzMw{grid-template-columns:24px 1fr;gap:2px 8px}.iq-symbol .tickerDescription-WjYk5eOQ{grid-column:2;max-width:130px}.iq-region-heading h1{font-size:24px;line-height:32px}.iq-region-heading{margin-bottom:20px}}
</style>
