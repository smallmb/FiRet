<script setup lang="ts">
import { Check, ChevronRight, ChevronLeft, X, Maximize } from '@lucide/vue'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getNewsArticle } from './api'
import { useNewsFeed } from './useNewsFeed'
import { DropdownMenuContent, DropdownMenuItem, DropdownMenuPortal, DropdownMenuRoot, DropdownMenuTrigger, Primitive } from 'reka-ui'
import '../../styles/typography.css'
import type { ReaderNewsItem } from './reader-types'
import { collapseDuplicateNews } from './duplicate-stories'
import optionsData from './filter-options.json'
import { FILTER_NAMES, isDomesticNewsSymbol, matchesNews, type FilterKind, type FilterOption, type NewsFilters } from './reader-model'
import NewsMeta from './NewsMeta.vue'
import NewsArticle from './NewsArticle.vue'
import NewsReaderDialog from './NewsReaderDialog.vue'
import NewsIcon from './NewsIcon.vue'
import SkeletonBlock from '../../components/ui/SkeletonBlock.vue'
import { isVisibleMarketNews } from './news-rules'

const route = useRoute(), router = useRouter()
const kinds = Object.keys(FILTER_NAMES) as FilterKind[]
const emptyFilters = (): NewsFilters => ({ watchlist: [], symbol: [], market: [], activity: [], country: [], source: [] })
const { payload, busy, error, load, now } = useNewsFeed()
const showFilters = ref(true)
const items = computed(() => (payload.value?.items || []).filter(isVisibleMarketNews) as ReaderNewsItem[])
const filters = computed<NewsFilters>(() => Object.fromEntries(kinds.map(key => [key, String(route.query[key] || '').split(',').filter(Boolean).slice(0, 100).map(value => key === 'source' ? optionsData.source.find(o => o.label === value)?.value || value : key === 'market' && value === '中国股票' ? 'stock' : key === 'country' && value === '中国' ? 'cn' : value)])) as NewsFilters)
const favorites = ref<string[]>([])
function readFavorites() { try { const saved = JSON.parse(localStorage.getItem('replica-favorites') || '[]'); favorites.value = Array.isArray(saved) ? saved.filter(v => typeof v === 'string') : [] } catch { favorites.value = [] } }
const sourceCode = (publisher: string) => optionsData.source.find(o => o.label === publisher)?.value || publisher
const visible = computed(() => collapseDuplicateNews(items.value.filter(item => matchesNews(item, filters.value, favorites.value, sourceCode))) as ReaderNewsItem[])
// 宽屏第一次进入时预览第一篇，关闭后新数据到达也不抢占阅读区。
const previewId = ref('')
watch(visible, rows => {
  if (!route.query.article && window.matchMedia('(min-width: 901px)').matches) previewId.value = rows[0]?.id || ''
}, { once: true })
// 稀疏类别仅在首次无结果时自动向历史翻页，避免持续轮询历史接口。
watch([visible, busy], ([rows, loading]) => {
  if (!loading && !error.value && !rows.length && payload.value?.has_more && payload.value.items.length < 600) void load(true)
})
const selectedId = computed(() => String(route.query.article || previewId.value))
// 全屏翻页只改变阅读器编号，保留分栏中选中的新闻和原有滚动位置。
const readerId = computed(() => typeof route.query.reader === 'string' ? route.query.reader : '')
const retainedArticle = ref<ReaderNewsItem>()
const selected = computed(() => items.value.find(item => item.id === selectedId.value) || (retainedArticle.value?.id === selectedId.value ? retainedArticle.value : undefined))
watch(selected, item => { if (item) retainedArticle.value = item })
const related = computed(() => selected.value ? collapseDuplicateNews(items.value.filter(item => item.publisher === selected.value?.publisher)).filter(item => item.id !== selectedId.value && item.title !== selected.value?.title).slice(0, 6) : [])
const chips = computed(() => kinds.filter(key => ['watchlist', 'symbol'].includes(key) || filters.value[key].length))
const reader = ref<HTMLElement>(), list = ref<HTMLElement>(), app = ref<HTMLElement>(), popover = ref<HTMLElement>(), searchInput = ref<HTMLInputElement>()
const activeFilter = ref<FilterKind | null>(null), search = ref(''), filterOpen = ref(false), feedback = ref(''), paneRatio = ref<number>()
const position = ref({ top: '0px', left: '0px' }), focused = ref(0)
const optionButtons: HTMLButtonElement[] = []
const rowButtons = new Map<string,HTMLButtonElement>()
let opener: HTMLButtonElement | undefined, toastTimer: ReturnType<typeof setTimeout> | undefined

// 所有筛选、文章选择和浏览器历史共用路由状态，不再替换页面 HTML。
function optionsFor(kind: FilterKind): FilterOption[] {
  if (kind === 'symbol') return [...new Map(items.value.flatMap(item => item.symbols).filter(s => isDomesticNewsSymbol(s.code)).map(s => [s.code, { value: s.code, label: s.name, description: s.code }])).values()]
  if (kind === 'watchlist') return [{ value: 'favorites', label: '我的自选股' }]
  if (kind === 'source') return [...new Set(items.value.map(item => item.publisher))].map(label => ({ value: sourceCode(label), label }))
  // 限制可选入口，保留历史查询参数及原始新闻。
  if (kind === 'country') return optionsData.country.filter(option => ['cn', 'hk'].includes(option.value))
  if (kind === 'market') return optionsData.market.filter(option => option.value !== 'bond')
  return []
}
const options = computed<(FilterOption & { kind?: FilterKind })[]>(() => {
  const available: (FilterOption & { kind?: FilterKind })[] = activeFilter.value ? optionsFor(activeFilter.value) : search.value ? kinds.flatMap(kind => optionsFor(kind).map(o => ({ ...o, kind }))) : kinds.map(kind => ({ value: kind, label: FILTER_NAMES[kind], kind }))
  const text = search.value.trim().toLocaleLowerCase()
  return text ? available.filter(o => `${o.label} ${o.value} ${o.description || ''}`.toLocaleLowerCase().includes(text)) : available
})
function chipText(key: FilterKind) { const values = filters.value[key]; return values.length ? values.map(value => optionsFor(key).find(o => o.value === value)?.label || value).join('、') : FILTER_NAMES[key] }
async function updateFilters(next: NewsFilters) {
  const query = { ...route.query }
  kinds.forEach(key => { if (next[key].length) query[key] = next[key].join(','); else delete query[key] })
  if (selected.value && !matchesNews(selected.value, next, favorites.value, sourceCode)) {
    previewId.value = ''
    delete query.article
  }
  await router.replace({ query }); if (list.value) list.value.scrollTop = 0
}
function pick(option: FilterOption & { kind?: FilterKind }) {
  if (!activeFilter.value && !search.value) { activeFilter.value = option.kind!; search.value = ''; focused.value = 0; return }
  const key = activeFilter.value || option.kind!
  const values = filters.value[key].includes(option.value) ? filters.value[key].filter(v => v !== option.value) : [...filters.value[key], option.value]
  void updateFilters({ ...filters.value, [key]: values })
}
function resetFilter() { void updateFilters(activeFilter.value ? { ...filters.value, [activeFilter.value]: [] } : emptyFilters()) }
function openFilter(key: FilterKind | null, event: MouseEvent) {
  opener = event.currentTarget as HTMLButtonElement; const bounds = opener.getBoundingClientRect()
  activeFilter.value = key; search.value = ''; focused.value = 0
  position.value = { top: `${Math.min(bounds.bottom + 8, innerHeight - 280)}px`, left: `${Math.max(12, Math.min(bounds.left, innerWidth - 372))}px` }
  popover.value?.showPopover(); void nextTick(() => searchInput.value?.focus())
}
function closeFilter() { popover.value?.hidePopover(); opener?.focus({ preventScroll: true }) }
function optionKey(event: KeyboardEvent) {
  const target = event.target as HTMLElement
  if (target !== searchInput.value && target.getAttribute('role') !== 'option') return
  const count = options.value.length; if (!count) return
  if (event.key === 'Enter') { event.preventDefault(); pick(options.value[focused.value]!); return }
  const next = event.key === 'ArrowDown' ? (focused.value + 1) % count : event.key === 'ArrowUp' ? (focused.value + count - 1) % count : event.key === 'Home' ? 0 : event.key === 'End' ? count - 1 : -1
  if (next < 0) return
  event.preventDefault(); focused.value = next; optionButtons[next]?.focus({ preventScroll: false })
}
async function selectArticle(id?: string) {
  const previous = selectedId.value
  previewId.value = ''
  const query = { ...route.query }; if (id) query.article = id; else delete query.article
  await router.replace({ query }); if (reader.value) reader.value.scrollTop = 0
  if (!id) rowButtons.get(previous)?.focus({ preventScroll:true })
}
async function rowKey(event:KeyboardEvent,index:number) {
  const count=visible.value.length
  const next=event.key==='ArrowDown'?(index+1)%count:event.key==='ArrowUp'?(index+count-1)%count:event.key==='Home'?0:event.key==='End'?count-1:-1
  if(next<0||!count)return
  event.preventDefault();const item=visible.value[next]!;await selectArticle(item.id);await nextTick();rowButtons.get(item.id)?.focus({preventScroll:false})
}
function symbolFilter(code: string) { void updateFilters({ ...filters.value, symbol: [code] }) }
function scroll(event: Event) { window.dispatchEvent(new CustomEvent('firet:page-scroll', { detail: { top: (event.target as HTMLElement).scrollTop } })) }
// 历史分享链接不依赖首屏列表，切换文章时取消上一次读取。
const articleStatus = ref('')
watch(selectedId, async (id, _, onCleanup) => {
  articleStatus.value = ''
  if (!id || previewId.value === id || selected.value || !/^rss-\d+$/.test(id)) return
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  articleStatus.value = '正在加载文章…'
  try {
    const item = await getNewsArticle(id, controller.signal)
    if (!controller.signal.aborted) {
      retainedArticle.value = item
      articleStatus.value = ''
    }
  } catch {
    if (!controller.signal.aborted) articleStatus.value = '文章不存在或暂不可用'
  }
}, { immediate: true })
async function copyLink() {
  try { await navigator.clipboard.writeText(new URL(router.resolve({ path: route.path, query: { ...route.query, article: selectedId.value } }).href, location.href).href); feedback.value = '链接已复制' } catch { feedback.value = '请复制地址栏链接' }
  if (toastTimer) clearTimeout(toastTimer); toastTimer = setTimeout(() => { feedback.value = '' }, 2000)
}
// 根据新闻区实际宽度限制分栏，给列表和正文保留可读空间。
function limitPaneRatio(value: number) {
  const width = app.value?.clientWidth || 1
  return Math.max(300 / width, Math.min(1 - 285 / width, value))
}
function resizePane(event: PointerEvent) {
  if (!(event.currentTarget as HTMLElement).hasPointerCapture(event.pointerId) || !app.value) return
  const bounds = app.value.getBoundingClientRect()
  paneRatio.value = limitPaneRatio((bounds.right - event.clientX) / bounds.width)
}
function paneKey(event: KeyboardEvent) {
  if (!['ArrowLeft', 'ArrowRight', 'Home'].includes(event.key)) return
  event.preventDefault()
  paneRatio.value = event.key === 'Home' ? undefined : limitPaneRatio((paneRatio.value ?? .4) + (event.key === 'ArrowLeft' ? .05 : -.05))
}
watch(search, () => { focused.value = 0 })
watch(selectedId, async () => { await nextTick(); if (reader.value) reader.value.scrollTo({ top: 0, behavior: 'instant' }); window.dispatchEvent(new CustomEvent('firet:page-scroll', { detail: { top: 0 } })) })
onMounted(() => { document.title = '新闻流 — FiReT'; readFavorites(); window.addEventListener('storage', readFavorites);  })
onBeforeUnmount(() => { if (toastTimer) clearTimeout(toastTimer); window.removeEventListener('storage', readFavorites); window.dispatchEvent(new CustomEvent('firet:page-scroll', { detail: { top: 0 } })) })
</script>

<template>
  <main id="news-screener-page" class="native-news-flow" data-vue-page="news-flow" :aria-busy="busy">
    <div ref="app" class="nf-app" :class="{ 'nf-has-reader': selected }" :style="paneRatio ? { '--nf-reader-ratio': `${paneRatio * 100}%` } : undefined">
      <section class="nf-feed" :class="{ 'nf-feed-with-reader': selected }" aria-label="新闻流"><header class="nf-header"><h1>新闻流</h1><div class="nf-title-row"><div class="nf-feed-picker"><DropdownMenuRoot><DropdownMenuTrigger class="nf-feed-title"><span>{{ filters.watchlist.length ? '自选股新闻' : '完整新闻流' }}</span><NewsIcon name="down" :size="18"/></DropdownMenuTrigger><DropdownMenuPortal><DropdownMenuContent align="start" :side-offset="8" class="firet-overview-menu"><DropdownMenuItem class="firet-select-item" @select="updateFilters({ ...filters, watchlist: [] })"><span>完整新闻流</span><Check v-if="!filters.watchlist.length" :size="14" class="firet-select-check" /></DropdownMenuItem><DropdownMenuItem class="firet-select-item" @select="updateFilters({ ...filters, watchlist: ['favorites'] })"><span>自选股新闻</span><Check v-if="filters.watchlist.length" :size="14" class="firet-select-check" /></DropdownMenuItem></DropdownMenuContent></DropdownMenuPortal></DropdownMenuRoot></div><button class="nf-icon-button" data-action="toggle-filters" :aria-label="showFilters ? '隐藏过滤器' : '显示过滤器'" :aria-expanded="showFilters" @click="showFilters = !showFilters"><NewsIcon :name="showFilters?'up':'down'"/></button></div></header>
        <div v-show="showFilters" id="nf-filters" class="nf-filters [scrollbar-width:none]" aria-label="新闻过滤器"><button v-for="key in chips" :key="key" class="nf-filter-chip" :class="{ selected: filters[key].length }" :data-filter="key" aria-haspopup="dialog" :aria-expanded="filterOpen && activeFilter === key" @click="openFilter(key, $event)"><span>{{ chipText(key) }}</span><NewsIcon name="down" :size="16"/></button><button class="nf-add-filter" data-action="add-filter" aria-label="添加过滤器" @click="openFilter(null, $event)"><NewsIcon name="plus"/>添加过滤器</button><button v-if="kinds.some(key => filters[key].length)" class="nf-reset" @click="updateFilters(emptyFilters())">重置</button></div>
        <div v-if="articleStatus && !selected" role="status" class="px-6 py-2">
          <div v-if="articleStatus.includes('加载')" class="space-y-2 py-2" aria-label="正在加载文章">
            <SkeletonBlock width="180px" height="14px" />
            <SkeletonBlock width="92%" height="16px" />
          </div>
          <span v-else>{{ articleStatus }}</span>
        </div>
        <ul ref="list"  class="nf-list m-0 min-h-0 flex-1 list-none overflow-auto overscroll-contain p-0" aria-label="新闻列表" :aria-busy="busy" @scroll.passive="scroll">
          <template v-if="busy && !payload">
            <li v-for="n in 10" :key="`nf-skel-${n}`" class="nf-skel-item" :role="n === 1 ? 'status' : undefined" :aria-label="n === 1 ? '正在加载新闻列表' : undefined">
              <div class="nf-skel-meta">
                <SkeletonBlock width="76px" height="12px" radius="4px" />
                <SkeletonBlock width="52px" height="12px" radius="4px" />
              </div>
              <SkeletonBlock width="94%" height="15px" radius="4px" />
              <SkeletonBlock width="68%" height="15px" radius="4px" />
            </li>
          </template>
          <li v-else-if="error" class="nf-empty" role="alert">{{ error }} <button @click="load()">重试</button></li><li v-else-if="!visible.length" class="nf-empty">暂无新闻</li><li v-for="(item,index) in visible" class="flex" :key="item.id"><Primitive as="button"
          :ref="el => { if (el) rowButtons.set(item.id,(el as { $el: HTMLButtonElement }).$el); else rowButtons.delete(item.id) }"
          class="nf-news-row hover-row inset-row flex w-full rounded-lg cursor-pointer flex-col gap-1 box-border border-0 border-b border-solid border-current/10 px-5 py-3 text-left font-sans text-ink"
          :class="item.id === selectedId ? 'bg-ink/15' : 'bg-transparent'" :data-news-id="item.id"
          :aria-pressed="item.id === selectedId" @click="selectArticle(item.id)" @keydown="rowKey($event,index)">
          <NewsMeta :item="item" :now="now" />
          <span class="line-clamp-2 text-sm/5 font-medium wrap-anywhere">{{ item.title }}</span>
        </Primitive></li></ul><footer class="nf-list-footer"><span>{{ visible.length }} 条新闻</span><Primitive v-if="payload?.has_more" as="button" class="cursor-pointer border-0 bg-transparent text-focus hover:opacity-75" :disabled="busy" @click="load(true)">{{ busy ? '加载中…' : '加载更多' }}</Primitive><span>北京时间</span></footer>
      </section>
      <div v-if="selected" class="nf-splitter-container"><span class="nf-splitter" role="separator" tabindex="0" aria-label="调整阅读区宽度" aria-orientation="vertical" aria-valuemin="25" aria-valuemax="85" :aria-valuenow="Math.round((paneRatio ?? 0.4)*100)" @pointerdown="($event.currentTarget as HTMLElement).setPointerCapture($event.pointerId)" @pointermove="resizePane" @keydown="paneKey"/></div>
      <aside v-if="selected" ref="reader" class="nf-reader" tabindex="0" aria-label="新闻阅读区" @scroll.passive="scroll">
        <div class="nf-reader-toolbar">
          <RouterLink aria-label="全屏阅读" class="mr-2 grid size-9 place-items-center rounded-lg text-subtle hover:bg-hovered"
            :to="{path:route.path,query:{...route.query,reader:selected.id},hash:route.hash,state:{newsReturn:route.path}}">
            <Maximize :size="18"/>
          </RouterLink>
          <Primitive as="button" data-action="close-reader" aria-label="关闭新闻阅读区" @click="selectArticle()"><NewsIcon name="close" :size="28"/></Primitive>
        </div>
        <NewsArticle :key="selected.id" :item="selected" :related="related" :latest="visible.filter(s=>s.id!==selectedId && s.title!==selected?.title)" @symbol="symbolFilter" @select="selectArticle" @copy="copyLink"/>
      </aside>
    </div>
    <NewsReaderDialog v-if="readerId" :id="readerId" :items="visible" query-key="reader"/>
    <div id="nf-filter-popover" ref="popover" popover="auto" role="dialog" :aria-label="activeFilter ? FILTER_NAMES[activeFilter] : '添加过滤器'" class="nf-filter-popover" :class="{ 'nf-symbol-dialog': activeFilter === 'symbol' }" :style="position" @toggle="filterOpen = ($event as ToggleEvent).newState === 'open'" @keydown="optionKey"><div class="nf-popover-heading"><button v-if="activeFilter" aria-label="返回过滤器" @click="activeFilter = null; search = ''"><ChevronLeft class="inline-block align-middle" :size="16" aria-hidden="true" /></button><strong id="nf-filter-title">{{ activeFilter ? FILTER_NAMES[activeFilter] : '添加过滤器' }}</strong><button aria-label="关闭过滤器" @click="closeFilter"><X class="inline-block align-middle" :size="16" aria-hidden="true" /></button></div><input ref="searchInput" v-model="search" :placeholder="activeFilter === 'symbol' ? '名称、商品代码' : '搜索'" aria-label="搜索筛选项" type="search" @keydown.esc.prevent="closeFilter"><div id="nf-filter-options" role="listbox" :aria-multiselectable="Boolean(activeFilter)" class="nf-filter-options"><button v-for="(option, i) in options" :key="`${option.kind || activeFilter}:${option.value}`" :ref="el => { if (el) optionButtons[i] = el as HTMLButtonElement }" role="option" :aria-selected="Boolean(activeFilter && filters[activeFilter].includes(option.value))" :data-value="option.value" :tabindex="i === focused ? 0 : -1" @focus="focused = i" @click="pick(option)"><img v-if="option.image" :src="option.image" alt=""><span><small v-if="option.kind && search">{{ FILTER_NAMES[option.kind] }} → </small>{{ option.label }}<small v-if="option.description">{{ option.description }}</small></span><span v-if="activeFilter && filters[activeFilter].includes(option.value)" aria-hidden="true">✓</span><span v-else-if="!activeFilter && !search" aria-hidden="true"><ChevronRight class="inline-block align-middle" :size="16" aria-hidden="true" /></span></button><p v-if="!options.length" class="nf-empty">没有匹配的筛选项</p></div><footer><button @click="resetFilter">重置</button><button @click="closeFilter">完成</button></footer></div>
    <span v-if="feedback" class="nf-feedback" role="status">{{ feedback }}</span>
  </main>
</template>

<style scoped>
/* 新闻流采用参考页的紧凑列宽与分栏，内容背景延伸至沉浸导航后方。 */
.native-news-flow{position:fixed;inset:var(--site-header-height,64px) var(--copilot-content-inset,0px) 0 0;transition:right .22s ease-out;color:var(--color-text-primary);background:var(--color-bg-primary);font:400 14px/18px -apple-system,BlinkMacSystemFont,'Trebuchet MS',Roboto,Ubuntu,sans-serif}:deep(button),input{font-family:inherit}.nf-app{position:relative;container-type:inline-size;container-name:nf-flow;display:flex;width:100%;height:100%;min-width:0}.nf-feed{display:flex;flex:1;flex-direction:column;min-width:0;height:100%;box-sizing:border-box}.nf-header{padding:12px 20px 14px}h1{font-size:14px;line-height:18px;font-weight:400;margin:0 0 12px}.nf-title-row{display:flex;gap:12px;align-items:center}.nf-feed-picker{position:relative;min-width:0;margin-right:auto}.nf-feed-title{display:inline-flex;align-items:center;gap:8px;font-size:24px;line-height:32px;font-weight:600;padding:0;border:0;background:none;color:inherit;cursor:pointer}.nf-feed-menu{position:absolute;z-index:20;left:0;top:calc(100% + 8px);width:200px;padding:6px;border:1px solid #787b8640;border-radius:8px;background:var(--color-bg-primary);box-shadow:0 8px 30px #0003}.nf-feed-menu button{display:block;width:100%;text-align:left;padding:12px;border:0;background:none;color:inherit;cursor:pointer}.nf-preview-note{font-size:14px;color:var(--color-text-secondary);cursor:help}.nf-icon-button{display:grid;place-items:center;width:34px;height:34px;background:none;border:1px solid #787b8640;border-radius:8px;color:inherit;font-size:24px;cursor:pointer}.nf-filters{display:flex;gap:8px;padding:0 20px 14px;overflow:auto;flex-shrink:0}.nf-filters button{flex-shrink:0;height:34px;border:1px solid #787b8640;border-radius:6px;padding:0 12px;background:transparent;color:inherit;font:inherit;font-size:14px;line-height:20px;font-weight:400;white-space:nowrap;cursor:pointer}.nf-filter-chip,.nf-add-filter{display:inline-flex;align-items:center;justify-content:center;gap:4px}.nf-filter-chip.selected{color:inherit;border-color:transparent;background:var(--control-selected)}.nf-filters .nf-reset{border:0;color:var(--color-text-secondary)}.nf-list-footer{display:flex;justify-content:space-between;gap:16px;padding:10px 64px 10px 20px;font-size:12px;color:var(--color-text-secondary);border-top:1px solid #787b8630}.nf-reader{width:clamp(300px,var(--nf-reader-ratio,40%),calc(100% - 285px));container-type:inline-size;container-name:nf-reader;flex-shrink:0;height:100%;overflow-y:auto;background:var(--color-bg-primary);overscroll-behavior:contain}/* 关闭操作只占右侧角落，不在滚动正文上方覆盖整行。 */
.nf-reader-toolbar{display:flex;justify-content:flex-end;align-items:center;height:48px;padding:0 16px}
.nf-reader-toolbar button{display:grid;place-items:center;width:30px;height:30px;border:0;border-radius:6px;background:none;color:inherit;font-size:20px;cursor:pointer}.nf-splitter-container{width:5px;flex:none;border-inline:1px solid #787b8630}.nf-splitter{display:block;height:100%;cursor:col-resize;touch-action:none}.nf-splitter:hover{background:#2962ff}.nf-empty{padding:32px 20px;text-align:center;color:var(--color-text-secondary)}.nf-skel-item{display:flex;flex-direction:column;gap:8px;padding:14px 20px;border-bottom:1px solid color-mix(in srgb,currentColor 10%,transparent)}.nf-skel-meta{display:flex;align-items:center;gap:10px}.nf-empty button{border:1px solid #787b8640;border-radius:6px;padding:6px 12px;background:transparent;color:inherit;cursor:pointer}.nf-filter-popover{position:fixed;inset:auto;margin:0;width:min(360px,calc(100vw - 24px));max-height:min(560px,calc(100dvh - 100px));padding:0;border:1px solid #787b8650;border-radius:12px;color:var(--color-text-primary);background:var(--color-bg-primary);box-shadow:0 8px 32px #0004;font:400 14px/20px -apple-system,BlinkMacSystemFont,'Trebuchet MS',Roboto,Ubuntu,sans-serif}.nf-popover-heading{display:flex;align-items:center;gap:10px;padding:12px}.nf-popover-heading strong{flex:1;font-size:16px;font-weight:600}.nf-popover-heading button{border:0;background:none;color:inherit;font-size:24px;cursor:pointer}.nf-filter-popover input{display:block;width:calc(100% - 24px);box-sizing:border-box;padding:10px 12px;margin:0 12px 8px;border:1px solid #787b8640;border-radius:6px;background:transparent;color:inherit;font:inherit}.nf-filter-options{max-height:320px;overflow:auto}.nf-filter-options button{border-radius:8px;display:flex;align-items:center;gap:12px;width:100%;min-height:44px;padding:10px 16px;border:0;background:none;color:inherit;text-align:left;font:inherit;cursor:pointer}.nf-filter-options button:hover,.nf-filter-options button[aria-selected=true]{background:color-mix(in srgb,var(--color-text-primary) 8%,var(--color-bg-primary))}.nf-filter-options button>span:first-of-type{flex:1}.nf-filter-options img{width:24px;height:24px;border-radius:50%}.nf-filter-options small{display:block;color:var(--color-text-secondary);font-size:12px}.nf-filter-popover footer{display:flex;justify-content:space-between;padding:10px 12px;border-top:1px solid #787b8630}.nf-filter-popover footer button{border:0;border-radius:6px;padding:8px 12px;background:transparent;color:inherit;font:inherit;cursor:pointer}.nf-filter-popover footer button:last-child{background:#2962ff;color:#fff}.nf-feedback{position:fixed;bottom:24px;left:50%;transform:translateX(-50%);padding:12px 20px;border:1px solid #787b8640;border-radius:8px;background:var(--color-bg-primary);color:var(--color-text-primary);z-index:120}button:focus-visible,a:focus-visible,[tabindex]:focus-visible{outline:2px solid #2962ff;outline-offset:-2px}@container nf-flow (max-width:680px){.nf-feed-with-reader{display:none}.nf-reader{position:absolute;inset:0;width:100%;z-index:15}.nf-splitter-container{display:none}.nf-feed-title{font-size:20px;line-height:28px}}@media(max-width:600px){.nf-feed-title{font-size:18px;line-height:24px}}@media(prefers-reduced-motion:reduce){.native-news-flow{transition:none}*{scroll-behavior:auto!important}}
</style>
