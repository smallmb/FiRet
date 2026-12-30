<script setup lang="ts">

import { computed, onBeforeUnmount, ref, watch } from 'vue'
import {
  PopoverContent,
  PopoverPortal,
  PopoverRoot,
  PopoverTrigger,
  Primitive,
  SelectContent,
  SelectItem,
  SelectItemIndicator,
  SelectItemText,
  SelectPortal,
  SelectRoot,
  SelectTrigger,
  SelectViewport,
  TabsList,
  TabsRoot,
  TabsTrigger,
} from 'reka-ui'
import { Check, ChevronDown, Search } from '@lucide/vue'
import '../../styles/typography.css'
import { useRoute, useRouter } from 'vue-router'
import type { ApiResponse } from '../../platform/api-types'
import { getScreenerLogo, getStockScreener, type ScreenerStock, type ScreenerResult } from './screener-api'
import { CATEGORIES, CATEGORY_LABELS, PAGE_SIZE, RANK_LABELS, RANK_TITLES, SORTABLE_FIELDS } from './screener'
import pageStyles from './screener-styles.json'
import commonStyles from '../../layout/common-styles.json'
import ScreenerTable from './ScreenerTable.vue'
import SiteFooter from '../../layout/SiteFooter.vue'

type ScreenerMarket = 'CN' | 'HKEX'

const stylesheets = pageStyles.filter(href => !commonStyles.includes(href))
const route = useRoute()
const router = useRouter()
// 独立筛选器与市场榜单复用后端排序、分页和字段集合。
const standalone = computed(() => route.name === 'native-screener')
const market = computed<ScreenerMarket>(() => route.query.market === 'HKEX' ? 'HKEX' : 'CN')
const marketOptions = {
  CN: { name: '中国股票', region: '中国大陆', flag: '/assets/7303ab24661c5848-CN.svg' },
  HKEX: { name: '中国香港股票', region: '中国香港', flag: '/assets/hong-kong-flag.svg' },
} as const
const sectionOpen = ref(false)
const filterText = ref('')
const filtered = computed(() => items.value.filter(row => (row.code + row.name).includes(filterText.value.trim())))
const rank = computed(() => {
  // 明确榜单路径优先；所有股票模板继续识别旧的查询参数链接。
  const pathRank = String(route.params.rank || 'all-stocks')
  const value = pathRank === 'all-stocks' && typeof route.query.screener_rank === 'string'
    ? route.query.screener_rank : pathRank
  return Object.hasOwn(RANK_TITLES, value) ? value : 'all-stocks'
})
const title = computed(() => {
  const base = RANK_TITLES[rank.value]!
  return market.value === 'HKEX' ? base.replace('中国', '香港') : base
})
const sectionLinks = computed(() => {
  const query = market.value === 'HKEX' ? { market: 'HKEX' } : {}
  return [
    { key: 'movers', label: '行情榜单', to: { path: '/markets/stocks-china/market-movers-all-stocks/', query }, active: true },
    { key: 'overview', label: '股票概览', to: { path: '/markets/stocks-china/', query }, active: false },
    { key: 'sectors', label: '板块和行业', to: { path: '/markets/stocks-china/sectorandindustry-sector/', query }, active: false },
    { key: 'screener', label: '股票筛选器', to: { path: '/screener/', query }, active: false },
  ]
})
const category = ref('overview')
const columns = computed(() => CATEGORIES[category.value]!)
const sort = ref('MarketCap')
const order = ref<'asc' | 'desc'>('desc')
const items = ref<ScreenerStock[]>([])
const total = ref(0)
const page = ref(0)
const hasMore = ref(false)
const busy = ref(false)
const error = ref('')
const notice = ref('暂无符合条件的股票')
const emptyMessage = computed(() => error.value || notice.value)
const provenance = ref<ApiResponse<ScreenerResult> | null>(null)
let controller: AbortController | undefined
const logoController = new AbortController()
const logoTimers = new Set<ReturnType<typeof setTimeout>>()

function rankHref(key: string): string {
  const params = new URLSearchParams()
  if (key !== 'all-stocks') params.set('screener_rank', key)
  if (market.value === 'HKEX') params.set('market', 'HKEX')
  const qs = params.toString()
  return `/markets/stocks-china/market-movers-all-stocks/${qs ? `?${qs}` : ''}`
}

function selectMarket(value: unknown): void {
  if (value !== 'CN' && value !== 'HKEX') return
  if (value === market.value) return
  const query = { ...route.query }
  if (value === 'HKEX') query.market = 'HKEX'
  else delete query.market
  void router.push({ path: route.path, query })
}

// 缺图仅预热首屏少量股票，复查任务、请求和延时均随页面卸载取消。
async function warmLogos(batch: ScreenerStock[]): Promise<void> {
  for (const item of batch.filter(stock => !stock.logo_url).slice(0, 8)) {
    const check = async (attempt: number) => {
      try {
        const response = await getScreenerLogo(item.symbol, logoController.signal)
        if (logoController.signal.aborted) return
        const url = response.data?.logo_url
        if (url?.startsWith('/api/v1/market/logos/')) {
          const current = items.value.find(stock => stock.symbol === item.symbol)
          if (current) current.logo_url = url
        } else if (response.data?.prewarming && attempt < 2) {
          const timer = setTimeout(() => { logoTimers.delete(timer); void check(attempt + 1) }, attempt ? 2500 : 1200)
          logoTimers.add(timer)
        }
      } catch (err) {
        if (!logoController.signal.aborted) console.warn('[StockScreener] Failed to warm logo for', item.symbol, err)
      }
    }
    void check(0)
  }
}

async function loadPage(append = false, keepPrevious = false): Promise<void> {
  if (append && (busy.value || !hasMore.value)) return
  controller?.abort()
  const current = new AbortController()
  controller = current
  busy.value = true
  error.value = ''
  if (!append && !keepPrevious) {
    items.value = []
    total.value = 0
    page.value = 0
    hasMore.value = false
    provenance.value = null
  }
  try {
    const response = await getStockScreener({
      market: market.value,
      rank: rank.value, category: category.value, sort: sort.value, order: order.value,
      page: append ? page.value + 1 : 1, page_size: PAGE_SIZE,
    }, current.signal)
    // 只接受最后一次请求；快速切换分类、市场或榜单时旧结果不得覆盖新状态。
    if (current.signal.aborted || controller !== current) return
    if (!response.data || response.status === 'failed') throw new Error('暂时无法获取股票数据，请重试')
    const data = response.data
    items.value = append ? [...items.value, ...data.items] : data.items
    total.value = data.total
    page.value = data.page
    hasMore.value = data.has_more
    notice.value = data.rank_available === false ? (data.rank_notice || '该榜单暂无可用数据') : '暂无符合条件的股票'
    provenance.value = response
    void warmLogos(data.items)
  } catch (err) {
    if (!current.signal.aborted && controller === current) {
      console.warn('[StockScreener] Failed to load screener page:', err)
      error.value = '暂时无法获取股票数据，请重试'
    }
  } finally {
    if (controller === current) busy.value = false
  }
}

function selectCategory(value: string): void {
  if (!Object.hasOwn(CATEGORIES, value) || value === category.value) return
  category.value = value
  const nextFields = new Set(CATEGORIES[value]!.map(col => col[0]))
  if (nextFields.has('MarketCap')) {
    sort.value = 'MarketCap'
    order.value = 'desc'
  } else {
    sort.value = 'TickerUniversal'
    order.value = 'asc'
  }
  void loadPage(false, items.value.length > 0)
}

function selectRank(value: unknown): void {
  if (typeof value !== 'string' || !Object.hasOwn(RANK_LABELS, value)) return
  const nextQuery = { ...route.query }
  if (value === 'all-stocks') delete nextQuery.screener_rank
  else nextQuery.screener_rank = value
  void router.replace({ path: route.path, query: nextQuery })
}

function sortBy(field: string): void {
  if (!SORTABLE_FIELDS.has(field)) return
  order.value = sort.value === field ? (order.value === 'asc' ? 'desc' : 'asc')
    : ['TickerUniversal', 'Sector'].includes(field) ? 'asc' : 'desc'
  sort.value = field
  void loadPage(false, items.value.length > 0)
}

watch([rank, market], () => {
  document.title = `${title.value} — ${market.value === 'HKEX' ? '香港股市' : '中国股市'} — FiReT`
  category.value = 'overview'
  sort.value = rank.value === 'all-stocks' ? 'MarketCap' : 'TickerUniversal'
  order.value = rank.value === 'all-stocks' ? 'desc' : 'asc'
  void loadPage()
}, { immediate: true })

onBeforeUnmount(() => {
  controller?.abort()
  logoController.abort()
  logoTimers.forEach(timer => clearTimeout(timer))
})
</script>

<template>
  <link v-for="href in stylesheets" :key="href" rel="stylesheet" :href="href" />
  <!-- 保留原页面布局，表格和列表交互由 Vue 组件管理。 -->
<div class="tv-main stock-screener-page">
<div class="js-container-android-notification"></div>
<div class="js-container-ios-notification"></div>
<main aria-label="主要内容" class="tv-content" id="tv-content" tabindex="-1">
<section v-if="standalone" class="region-view page-document standalone-screener">
  <header class="screener-toolbar">
    <div class="screener-toolbar-left">
      <SelectRoot :model-value="market" @update:model-value="selectMarket">
        <SelectTrigger class="screener-market-pill" aria-label="市场地区">
          <img :src="marketOptions[market].flag" alt="" width="18" height="18" />
          <span>{{ marketOptions[market].region }}</span>
          <ChevronDown :size="15" :stroke-width="2.5" aria-hidden="true" />
        </SelectTrigger>
        <SelectPortal>
          <SelectContent position="popper" :side-offset="6" class="firet-overview-menu">
            <SelectViewport>
              <SelectItem v-for="(opt, key) in marketOptions" :key="key" :value="key" class="screener-select-item">
                <img :src="opt.flag" alt="" width="18" height="18" />
                <SelectItemText>{{ opt.region }}</SelectItemText>
                <SelectItemIndicator class="screener-select-check"><Check :size="15" /></SelectItemIndicator>
              </SelectItem>
            </SelectViewport>
          </SelectContent>
        </SelectPortal>
      </SelectRoot>

      <SelectRoot :model-value="rank" @update:model-value="selectRank">
        <SelectTrigger class="screener-rank-trigger" aria-label="股票范围">
          <span>{{ RANK_LABELS[rank] || '所有股票' }}</span>
          <ChevronDown :size="20" :stroke-width="2.5" aria-hidden="true" />
        </SelectTrigger>
        <SelectPortal>
          <SelectContent position="popper" :side-offset="6" class="firet-overview-menu screener-rank-menu">
            <SelectViewport>
              <SelectItem v-for="(label, key) in RANK_LABELS" :key="key" :value="key" class="screener-select-item">
                <SelectItemText>{{ label }}</SelectItemText>
                <SelectItemIndicator class="screener-select-check"><Check :size="15" /></SelectItemIndicator>
              </SelectItem>
            </SelectViewport>
          </SelectContent>
        </SelectPortal>
      </SelectRoot>

      <span v-if="total > 0" class="screener-total-badge">{{ total.toLocaleString('en-US') }} 只</span>
    </div>

    <div class="screener-search-box">
      <Search :size="15" class="screener-search-icon" aria-hidden="true" />
      <input v-model="filterText" type="search" placeholder="搜索代码或名称" aria-label="在已加载股票中搜索" />
    </div>
  </header>

  <TabsRoot :model-value="category" @update:model-value="selectCategory(String($event))">
    <TabsList aria-label="数据分类" class="screener-category-tabs">
      <TabsTrigger v-for="(label,key) in CATEGORY_LABELS" :key="key" :value="key" class="screener-category-tab">{{label}}</TabsTrigger>
    </TabsList>
  </TabsRoot>

  <div class="screener-table-shell">
    <ScreenerTable :busy="busy" :columns="columns" :items="filtered" :market="market" :message="filterText?'已加载股票中没有匹配项':emptyMessage" :order="order" :sort="sort" :total="filterText?filtered.length:total" @sort="sortBy"/>
  </div>

  <Primitive v-if="error || hasMore || (busy && items.length)" as="button" class="screener-load-more" :disabled="busy" @click="loadPage(!error)">{{busy?'加载中…':error?'重试':'加载更多'}}</Primitive>
</section>
<div v-else class="js-market-page-screener-tab-container"  data-props-id="Royngm" data-render-mode="modern">
<div class="marketHeader-ehTTl5sc withBreadcrumbs-ehTTl5sc">
<div class="pageHead-RmPELyLI">
<div class="landingHeader-RZE78cDu withBreadcrumbs-RZE78cDu">
<nav aria-label="面包屑导航" class="breadcrumbsContainer-nhIKRd5K breadcrumbsContainerScroll-nhIKRd5K">
<ul class="breadcrumbsList-nhIKRd5K breadcrumbs-RZE78cDu">
<li class="breadcrumbsListItem-nhIKRd5K"><a class="breadcrumb-Zbu2hlfp apply-overflow-tooltip apply-overflow-tooltip--allow-text apply-overflow-tooltip--check-children textButton-_C3FMGUx link-_C3FMGUx light-gray-_C3FMGUx small-_C3FMGUx" :href="'/markets/'"><span class="background-_C3FMGUx states-without-bg-_C3FMGUx"></span><span class="content-_C3FMGUx"><span class="breadcrumbContent-Zbu2hlfp">市场</span></span></a></li>
<li class="breadcrumbsListItem-nhIKRd5K"><span aria-hidden="true" class="divider-Zbu2hlfp small-Zbu2hlfp">/</span><a class="breadcrumb-Zbu2hlfp apply-overflow-tooltip apply-overflow-tooltip--allow-text apply-overflow-tooltip--check-children textButton-_C3FMGUx link-_C3FMGUx light-gray-_C3FMGUx small-_C3FMGUx" :href="market === 'HKEX' ? '/markets/china/?market=HKEX' : '/markets/china/'"><span class="background-_C3FMGUx states-without-bg-_C3FMGUx"></span><span class="content-_C3FMGUx"><span class="breadcrumbContent-Zbu2hlfp">{{ marketOptions[market].region }}</span></span></a></li>
<li class="breadcrumbsListItem-nhIKRd5K"><span aria-hidden="true" class="divider-Zbu2hlfp small-Zbu2hlfp">/</span><a class="breadcrumb-Zbu2hlfp apply-overflow-tooltip apply-overflow-tooltip--allow-text apply-overflow-tooltip--check-children textButton-_C3FMGUx link-_C3FMGUx light-gray-_C3FMGUx small-_C3FMGUx" :href="market === 'HKEX' ? '/markets/stocks-china/?market=HKEX' : '/markets/stocks-china/'"><span class="background-_C3FMGUx states-without-bg-_C3FMGUx"></span><span class="content-_C3FMGUx"><span class="breadcrumbContent-Zbu2hlfp">股票</span></span></a></li>
<li class="breadcrumbsListItem-nhIKRd5K"><span aria-hidden="true" class="divider-Zbu2hlfp small-Zbu2hlfp">/</span><a aria-current="page" class="breadcrumb-Zbu2hlfp apply-overflow-tooltip apply-overflow-tooltip--allow-text apply-overflow-tooltip--check-children currentPage-Zbu2hlfp textButton-_C3FMGUx link-_C3FMGUx dimmed-_C3FMGUx light-gray-_C3FMGUx small-_C3FMGUx" href="#" tabindex="-1"><span class="background-_C3FMGUx states-without-bg-_C3FMGUx"></span><span class="content-_C3FMGUx"><span class="breadcrumbContent-Zbu2hlfp">{{ title }}</span></span></a></li></ul></nav>
<div class="category-RZE78cDu category-ehTTl5sc">
  <SelectRoot :model-value="market" @update:model-value="selectMarket">
    <SelectTrigger class="button-JgOVUs5f" aria-label="切换股票市场">
      <img alt="" class="logo-VCNKubWq xsmall-VCNKubWq flag-JgOVUs5f wrapper-hct2yJvK" :src="marketOptions[market].flag"/>
      <div class="container-O6hwAvjv">
        <h2 class="header-JgOVUs5f"><span class="noBreak-eLOYnvAP">{{ marketOptions[market].name }}<div class="arrowWrap-JgOVUs5f"><span aria-hidden="true" class="iconXSmall-JgOVUs5f" role="img"><svg height="12" viewBox="0 0 12 12" width="12" xmlns="http://www.w3.org/2000/svg"><path d="m1.02 4.76 1.3-1.52L6 6.36l3.69-3.12 1.29 1.52L6 8.98 1.02 4.76Z" fill="currentColor"></path></svg></span><span aria-hidden="true" class="iconSmall-JgOVUs5f" role="img"><svg height="16" viewBox="0 0 16 16" width="16" xmlns="http://www.w3.org/2000/svg"><path d="m.6 6.063 1.8-2.126L8 8.675l5.6-4.738 1.8 2.126L8 12.325.6 6.063z" fill="currentColor"></path></svg></span></div></span></h2>
      </div>
    </SelectTrigger>
    <SelectPortal>
      <SelectContent position="popper" :side-offset="6" class="region-view z-[6010] min-w-[200px] rounded-xl bg-surface p-1 font-sans text-ink shadow-xl ring-1 ring-subtle/30">
        <SelectViewport>
          <SelectItem v-for="(opt, key) in marketOptions" :key="key" :value="key" class="flex cursor-pointer items-center gap-2.5 rounded-lg px-3.5 py-2.5 text-sm outline-none data-[highlighted]:bg-hovered">
            <img :src="opt.flag" alt="" class="size-5 rounded-full">
            <SelectItemText>{{ opt.name }}</SelectItemText>
            <SelectItemIndicator class="ml-auto"><Check class="size-4 text-focus" /></SelectItemIndicator>
          </SelectItem>
        </SelectViewport>
      </SelectContent>
    </SelectPortal>
  </SelectRoot>
</div>
<div class="container-O6hwAvjv">
<div class="btnContainer-q4dkGMX6">
  <PopoverRoot v-model:open="sectionOpen">
    <PopoverTrigger class="headerBtn-q4dkGMX6" aria-label="切换股票页面">
      <div class="container-O6hwAvjv">
        <h2 class="header-q4dkGMX6"><span class="noBreak-eLOYnvAP">行情<div class="arrowWrap-q4dkGMX6"><span aria-hidden="true" class="iconSmall-q4dkGMX6" role="img"><svg height="16" viewBox="0 0 16 16" width="16" xmlns="http://www.w3.org/2000/svg"><path d="m.6 6.063 1.8-2.126L8 8.675l5.6-4.738 1.8 2.126L8 12.325.6 6.063z" fill="currentColor"></path></svg></span><span aria-hidden="true" class="iconLarge-q4dkGMX6" role="img"><svg height="28" viewBox="0 0 28 28" width="28" xmlns="http://www.w3.org/2000/svg"><path d="m.271 11.698 4.458-5.396L14 13.96l9.271-7.658 4.458 5.396L14 23.04.271 11.698z" fill="currentColor"></path></svg></span></div></span></h2>
      </div>
    </PopoverTrigger>
    <PopoverPortal>
      <PopoverContent align="center" :side-offset="8" class="region-view z-[6010] min-w-[180px] rounded-xl bg-surface p-1.5 font-sans text-ink shadow-xl ring-1 ring-subtle/30">
        <nav aria-label="股票栏目切换" class="flex flex-col gap-0.5">
          <RouterLink
            v-for="item in sectionLinks"
            :key="item.key"
            :to="item.to"
            class="flex items-center justify-between rounded-lg px-3.5 py-2.5 text-sm font-medium hover:bg-hovered"
            :class="item.active ? 'bg-hovered text-ink' : 'text-subtle'"
            @click="sectionOpen = false"
          >
            <span>{{ item.label }}</span>
            <Check v-if="item.active" class="size-4 text-focus" />
          </RouterLink>
        </nav>
      </PopoverContent>
    </PopoverPortal>
  </PopoverRoot>
</div></div></div></div></div>
<div class="container-BO1ZFYXY container-RNbPlPs_ withStickyButton-RNbPlPs_" data-query-type="media">
<div class="containerDesktopTabs-y9wjuz_B">
<div class="scrollWrap-hrQV_BZs overflowWrap-hrQV_BZs" data-name="round-tabs-anchors" style="--ui-lib-roundTabs-gap:8px">
<div aria-orientation="horizontal" class="roundTabs-hrQV_BZs start-hrQV_BZs" id="screener-page" role="tablist"><a v-for="(label, key) in RANK_LABELS" :key="key" :aria-selected="rank === key"
  :class="{ 'selected-Wa6TmGN3': rank === key }"
  class="roundTabButton-Wa6TmGN3 small-Wa6TmGN3 primary-Wa6TmGN3 enableCursorPointer-Wa6TmGN3 apply-overflow-tooltip apply-overflow-tooltip--check-children-recursively apply-overflow-tooltip--allow-text"
  :data-overflow-tooltip-text="label" :href="rankHref(key)"
  :id="'stocks_market_movers-' + key" role="tab" tabindex="0"><span class="content-Wa6TmGN3">{{ label }}</span></a><a class="roundButton-LEXhwY2Z roundButtonColor-bRjlnCjX gray-bRjlnCjX secondary-bRjlnCjX small-LEXhwY2Z link-cPE_ehv8 withEndSlot-LEXhwY2Z" :href="market === 'HKEX' ? '/screener/?market=HKEX' : '/screener/'"><span class="content-LEXhwY2Z"><span class="content-Wa6TmGN3">在筛选器中创建更多列表</span></span><span class="slot-LEXhwY2Z endSlot-LEXhwY2Z"><span aria-hidden="true" class="icon-y9wjuz_B" role="img"><svg height="18" viewBox="0 0 18 18" width="18" xmlns="http://www.w3.org/2000/svg"><path d="M7.83 3.92 12.28 9l-4.45 5.08-1.13-1L10.29 9l-3.6-4.09 1.14-.99Z" fill="currentColor"></path></svg></span></span></a></div></div></div>
<div class="containerMobileTabs-y9wjuz_B">
<div class="scrollWrap-hrQV_BZs overflowScroll-hrQV_BZs" data-name="round-tabs-anchors" style="--ui-lib-roundTabs-gap:8px">
<div aria-orientation="horizontal" class="roundTabs-hrQV_BZs start-hrQV_BZs" id="screener-page" role="tablist"><a v-for="(label, key) in RANK_LABELS" :key="key" :aria-selected="rank === key"
  :class="{ 'selected-Wa6TmGN3': rank === key }"
  class="roundTabButton-Wa6TmGN3 small-Wa6TmGN3 primary-Wa6TmGN3 enableCursorPointer-Wa6TmGN3 apply-overflow-tooltip apply-overflow-tooltip--check-children-recursively apply-overflow-tooltip--allow-text"
  :data-overflow-tooltip-text="label" :href="rankHref(key)"
  :id="'stocks_market_movers-' + key" role="tab" tabindex="0"><span class="content-Wa6TmGN3">{{ label }}</span></a></div></div>
<div class="containerMobileLinks-y9wjuz_B"><a class="roundButton-LEXhwY2Z roundButtonColor-bRjlnCjX gray-bRjlnCjX secondary-bRjlnCjX small-LEXhwY2Z link-cPE_ehv8 withEndSlot-LEXhwY2Z" :href="market === 'HKEX' ? '/screener/?market=HKEX' : '/screener/'" id="create-more-lists" role="link"><span class="content-LEXhwY2Z">在筛选器中创建更多列表</span><span class="slot-LEXhwY2Z endSlot-LEXhwY2Z"><span aria-hidden="true" class="icon-y9wjuz_B" role="img"><svg height="18" viewBox="0 0 18 18" width="18" xmlns="http://www.w3.org/2000/svg"><path d="M7.83 3.92 12.28 9l-4.45 5.08-1.13-1L10.29 9l-3.6-4.09 1.14-.99Z" fill="currentColor"></path></svg></span></span></a></div></div>
<div class="panel-RNbPlPs_">
<h1 class="titlePanel-RNbPlPs_">{{ title }}</h1>
<div class="descriptionPanel-RNbPlPs_">股票是可替代的金融工具，代表公司的所有权。交易者投资股票是为了利用买卖价格或股息之间的差异。查看下面的{{ market === 'HKEX' ? '所有香港股票' : '所有中国股票' }}，按代码排序。</div></div>
<div class="content-RNbPlPs_">
<div :data-as-of="provenance?.as_of || ''" :data-data-mode="provenance?.data_mode || 'unavailable'" class="root-aXX5cqHh" data-query-type="media">
<div class="marketHeader-d3fq3Ht9">
<div class="columnSetWrapper-qZiFS062">
<div class="scrollWrap-FaV0bK7e" data-name="square-tabs-buttons" style="--ui-lib-private-squareTabs-gap:8px">
<div aria-orientation="horizontal" class="squareTabs-FaV0bK7e small-RKKTRhZ6 small-FaV0bK7e" id="market-screener-header-columnset-tabs" role="tablist"><button :data-cursor-hint="label" :aria-description="label" v-for="(label, key) in CATEGORY_LABELS" :key="key" :aria-label="label" :id="key" @click="selectCategory(key)"
  :aria-selected="category === key" :class="{ 'selected-RKKTRhZ6': category === key }"
  class="squareTabButton-RKKTRhZ6 squareTabButton-FaV0bK7e small-RKKTRhZ6 small-FaV0bK7e" role="tab" tabindex="0">
  <span class="tabContent-RKKTRhZ6"><span class="content-FaV0bK7e">{{ label }}</span></span>
  <span aria-hidden="true" class="tabHiddenContent-RKKTRhZ6"><span class="content-FaV0bK7e">{{ label }}</span></span>
</button></div></div></div></div>
<div class="shadow-yMjdFTAn">
<div class="tableWrapSticky-RWJTYtFF withColumnSetsBar-RWJTYtFF"></div>
<div class="">
<div class="">
<div class="scrollWrap-F_MkGfxD">
<div class="stretch-Hjrma5sD">
<ScreenerTable :busy="busy" :columns="columns" :items="items" :market="market" :message="emptyMessage" :order="order" :sort="sort" :total="total" @sort="sortBy"></ScreenerTable></div></div></div></div></div></div>
<div class="stickyBlock-RNbPlPs_">
<div class="fakeContent-RNbPlPs_"></div><a class="stickyButton-RNbPlPs_ roundButton-LEXhwY2Z roundButtonColor-bRjlnCjX black-bRjlnCjX primary-bRjlnCjX small-LEXhwY2Z link-cPE_ehv8 withEndSlot-LEXhwY2Z" :href="market === 'HKEX' ? '/screener/?market=HKEX' : '/screener/'"><span class="content-LEXhwY2Z">在筛选器中创建更多列表</span><span class="slot-LEXhwY2Z endSlot-LEXhwY2Z"><span aria-hidden="true" class="icon-RNbPlPs_" role="img"><svg height="18" viewBox="0 0 18 18" width="18" xmlns="http://www.w3.org/2000/svg"><path d="M7.83 3.92 12.28 9l-4.45 5.08-1.13-1L10.29 9l-3.6-4.09 1.14-.99Z" fill="currentColor"></path></svg></span></span></a></div>
<div class="loadMoreWrapper-J9sCnI8o" v-if="error || hasMore || (busy && items.length)"><button :disabled="busy" @click="loadPage(!error)" class="button-PkqifcG3 button-mLEhCrVw xlarge-mLEhCrVw gray-mLEhCrVw secondary-mLEhCrVw apply-overflow-tooltip apply-overflow-tooltip--check-children-recursively apply-overflow-tooltip--allow-text apply-common-tooltip" data-overflow-tooltip-text="加载更多" tabindex="0"><span class="content-mLEhCrVw">{{ busy ? '加载中…' : error ? '重新加载' : '加载更多' }}</span></button></div></div></div></div>
</main>
<SiteFooter />
</div>
</template>

<style>
/* 宽表与页签在自己的容器滚动，公共页头由外层布局持续保留。 */
.stock-screener-page .scrollWrap-F_MkGfxD, .stock-screener-page .scrollWrap-FaV0bK7e { overflow-x: auto; }

/* 独立股票筛选器：参考 TradingView 筛选器紧凑工具栏、分类页签与表格容器层次。 */
.standalone-screener {
  min-height: 100vh;
  padding: calc(var(--site-header-height, 64px) + 18px) 24px 40px;
  box-sizing: border-box;
}

.screener-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding-bottom: 16px;
}

.screener-toolbar-left {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.screener-market-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 12px;
  border: 1px solid color-mix(in srgb, var(--color-text-primary, #131722) 14%, transparent);
  border-radius: 999px;
  background: var(--color-bg-primary, #fff);
  color: var(--color-text-primary, #131722);
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
}

.screener-market-pill img {
  border-radius: 50%;
  flex-shrink: 0;
}

.screener-market-pill:hover,
.screener-market-pill[data-state="open"] {
  background: var(--control-hover, #f0f0f0);
}

.screener-rank-trigger {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 40px;
  padding: 0 10px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  color: var(--color-text-primary, #131722);
  font-size: 24px;
  line-height: 32px;
  font-weight: 700;
  letter-spacing: -0.02em;
  cursor: pointer;
}

.screener-rank-trigger:hover,
.screener-rank-trigger[data-state="open"] {
  background: var(--control-hover, #f0f0f0);
}

.screener-total-badge {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 9px;
  border-radius: 999px;
  background: var(--control-hover, #f0f0f0);
  color: var(--color-text-secondary, #787b86);
  font-size: 12px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}

.screener-search-box {
  position: relative;
  display: inline-flex;
  align-items: center;
  width: min(260px, 100%);
}

.screener-search-icon {
  position: absolute;
  left: 12px;
  color: var(--color-text-secondary, #787b86);
  pointer-events: none;
}

.screener-search-box input {
  width: 100%;
  height: 36px;
  padding: 0 12px 0 36px;
  border: 1px solid color-mix(in srgb, var(--color-text-primary, #131722) 14%, transparent);
  border-radius: 999px;
  background: transparent;
  color: var(--color-text-primary, #131722);
  font: inherit;
  font-size: 13.5px;
  outline: none;
}

.screener-search-box input:focus {
  border-color: #2962ff;
}

.screener-category-tabs {
  display: flex;
  align-items: center;
  gap: 6px;
  overflow-x: auto;
  padding-bottom: 12px;
  border-bottom: 1px solid color-mix(in srgb, var(--color-text-primary, #131722) 10%, transparent);
  scrollbar-width: none;
}

.screener-category-tab {
  flex-shrink: 0;
  height: 34px;
  padding: 0 14px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--color-text-secondary, #787b86);
  font-size: 14px;
  font-weight: 500;
  white-space: nowrap;
  cursor: pointer;
}

.screener-category-tab:hover {
  background: var(--control-hover, #f0f0f0);
  color: var(--color-text-primary, #131722);
}

.screener-category-tab[data-state="active"] {
  background: var(--control-selected, #e3e3e3);
  color: var(--color-text-primary, #131722);
  font-weight: 600;
}

.screener-table-shell {
  margin-top: 4px;
  overflow-x: auto;
}

.screener-load-more {
  margin: 20px 0 8px;
  width: 100%;
  height: 42px;
  border: 1px solid color-mix(in srgb, var(--color-text-primary, #131722) 12%, transparent);
  border-radius: 10px;
  background: transparent;
  color: var(--color-text-primary, #131722);
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
}

.screener-load-more:hover:not(:disabled) {
  background: var(--control-hover, #f0f0f0);
}

.screener-rank-menu {
  max-height: 360px;
  overflow-y: auto;
}

.screener-select-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
  color: inherit;
  cursor: pointer;
  outline: none;
}

.screener-select-item[data-highlighted] {
  background: var(--control-hover, #f0f0f0);
}

.screener-select-check {
  margin-left: auto;
  color: #2962ff;
}
</style>
