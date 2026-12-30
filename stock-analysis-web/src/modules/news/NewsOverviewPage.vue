<script setup lang="ts">
import { ChevronRight } from '@lucide/vue'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { NewsItem } from './api'
import { useNewsFeed } from './useNewsFeed'
import { isVisibleMarketNews, newsRules } from './news-rules'
import { TabsRoot, TabsList, TabsTrigger, Primitive } from 'reka-ui'
import '../../styles/typography.css'
import { collapseDuplicateNews, type DisplayNewsItem } from './duplicate-stories'
import NewsReaderDialog from './NewsReaderDialog.vue'
import NewsCards from './NewsCards.vue'
import SkeletonBlock from '../../components/ui/SkeletonBlock.vue'
import SiteFooter from '../../layout/SiteFooter.vue'
import { createSectionScroll } from './section-scroll'

type GroupKey = 'market' | 'activity' | 'source'
interface Group { id: string; title: string; tabs: [string, string][] }
const route = useRoute()
const router = useRouter()
const { payload, busy, error, load, now } = useNewsFeed()
const floating = ref(false)
const sections: GroupKey[] = ['market', 'activity', 'source']
const activeSection = ref<GroupKey>('market')
let navigatingSection = false
const sectionScroll = createSectionScroll(() => { navigatingSection = false; onScroll() })
let scrollFrame = 0
const providerDefaults: [string, string][] = [['reuters', 'Reuters'], ['business_wire', 'BusinessWire'], ['fx168', 'FX168'], ['gelonghui', 'Gelonghui'], ['globenewswire', 'GlobeNewswire'], ['panews', 'PANews']]
const providerLabels = new Map(providerDefaults)
const providerValues = new Map(providerDefaults.map(([value, label]) => [label, value]))
const bases: Record<GroupKey, string> = { market: 'markets', activity: 'corporate-activity', source: 'top-providers' }
const marketCodes: Record<string, string> = { stocks: 'stock', etfs: 'etf', indices: 'index', bonds: 'bond', economy: 'economic' }
const category = computed(() => (Object.keys(bases) as GroupKey[]).find(key => bases[key] === route.params.section))
const stories = computed(() => route.params.section === 'top-stories')
const listView = computed(() => Boolean(category.value || stories.value))
const items = computed(() => [...(payload.value?.items || [])].filter(isVisibleMarketNews).sort((a, b) => (Date.parse(b.published_at || '') || 0) - (Date.parse(a.published_at || '') || 0)))

const groups = computed<Record<GroupKey, Group>>(() => {
  const counts = new Map<string, number>()
  items.value.forEach(item => counts.set(item.publisher, (counts.get(item.publisher) || 0) + 1))
  const providers: [string, string][] = [...counts].sort((a, b) => b[1] - a[1]).slice(0, 8)
    .map(([name]) => [providerValues.get(name) || name, name])
  const requested = String(route.params.value || '')
  if (category.value === 'source' && requested && !providers.some(([value]) => value === requested)) {
    providers.unshift([requested, providerLabels.get(requested) || requested])
  }
  return {
    market: { id: 'news_markets', title: '市场', tabs: [['all', '全部'], ['stocks', '股票'], ['indices', '指数'], ['bonds', '政府债券'], ['economy', '经济']] },
    activity: { id: 'news_corp_activity', title: '企业活动', tabs: [['all', '全部'], ['press_release', '公司公告'], ['financial_statement', '财务报表'], ['recommendation', '分析师'], ['esg', 'ESG与监管']] },
    source: { id: 'top_providers', title: '顶级供应商', tabs: providers },
  }
})
const selected = computed<Record<GroupKey, string>>(() => Object.fromEntries((Object.keys(bases) as GroupKey[]).map(key => {
  const raw = category.value === key && route.params.value ? String(route.params.value) : String(route.query[key] || '')
  const value = raw === 'financial-statements' ? 'financial_statement' : raw
  const match = groups.value[key].tabs.find(([id, label]) => id === value || label === value)
  return [key, match?.[0] || (key === 'market' && marketCodes[value] ? value : groups.value[key].tabs[0]?.[0] || '')]
})) as Record<GroupKey, string>)
const visibleGroups = computed(() => category.value ? [category.value] : stories.value ? ['stories' as const] : ['market', 'activity', 'source'] as const)
const title = computed(() => stories.value ? '热门故事' : category.value === 'market' ? '市场新闻' : category.value ? groups.value[category.value].title : '新闻')
function rowsFor(key: GroupKey | 'stories'): DisplayNewsItem[] {
  let rows = items.value
  if (key === 'market' && selected.value.market !== 'all') rows = rows.filter(item => newsRules.newsMarketCategory(item) === marketCodes[selected.value.market])
  if (key === 'activity') rows = rows.filter(item => {
    const values = newsRules.newsActivityCategories(item) || []
    return values.length > 0 && (selected.value.activity === 'all' || values.includes(selected.value.activity))
  })
  if (key === 'source') rows = rows.filter(item => item.publisher === (providerLabels.get(selected.value.source) || selected.value.source))
  const collapsed = collapseDuplicateNews(rows)
  return listView.value ? collapsed : collapsed.slice(0, 12)
}
// 仅数据或筛选条件变化时重算列表，滚动分区高亮不重复筛选新闻。
const visibleRows = computed(() => ({ market: rowsFor('market'), activity: rowsFor('activity'), source: rowsFor('source'), stories: rowsFor('stories') }))
// 低频栏目首批可能没有命中。限定自动回查范围，更多历史由用户主动加载。
watch([selected, busy, listView], () => {
  if (busy.value || error.value || !payload.value?.has_more || payload.value.items.length >= 600) return
  const key = category.value || 'market'
  if (visibleRows.value[key].length === 0) void load(true)
})
function categoryUrl(key: GroupKey, value = selected.value[key]): string {
  return `/news/${bases[key]}/${value === 'financial_statement' ? 'financial-statements' : encodeURIComponent(value)}/`
}
function flowUrl(key: GroupKey | 'stories'): string {
  const query = new URLSearchParams()
  if (key === 'source') query.set('source', providerLabels.get(selected.value.source) || selected.value.source)
  if (key === 'market' && selected.value.market !== 'all') query.set('market', marketCodes[selected.value.market]!)
  if (key === 'activity') query.set('activity', selected.value.activity === 'all' ? 'press_release,financial_statement,recommendation,esg,insider_trading' : selected.value.activity)
  return `/news-flow/${query.size ? '?' + query : ''}`
}
function selectTab(key: GroupKey, value: string): void {
  if (listView.value) {
    void router.replace(categoryUrl(key, value))
    return
  }
  void router.replace({ path: route.path, query: { ...route.query, [key]: value } })
}
function jump(key: GroupKey): void {
  activeSection.value = key
  const element = document.getElementById(groups.value[key].id)
  if (!element) return
  navigatingSection = true
  const headerHeight = document.querySelector('.site-header-container')?.getBoundingClientRect().height || 64
  sectionScroll.to(element, headerHeight + 76)
}
function onScroll(): void {
  if (scrollFrame) return
  scrollFrame = requestAnimationFrame(() => {
    scrollFrame = 0
    floating.value = window.scrollY > 160
    if (navigatingSection) return
    let next: GroupKey = 'market'
    for (const key of ['market', 'activity', 'source'] as GroupKey[]) {
      if ((document.getElementById(groups.value[key].id)?.getBoundingClientRect().top ?? Infinity) <= 200) next = key
    }
    activeSection.value = next
  })
}
function interruptScroll(): void { sectionScroll.cancel(); navigatingSection = false; onScroll() }
// 同一列表打开全屏阅读，保留分类、滚动位置和可独立刷新的文章编号。
const originalItems = computed(()=>new Map(items.value.map(row=>[row.id,row])))
const articleId = computed(()=>String(route.query.article || ''))
const group = computed(()=>{
  const key = route.query.group
  return key==='market'||key==='source'||key==='activity'||key==='stories' ? key : category.value || (stories.value?'stories':'market')
})
// 分享链接可能来自较早一页，优先使用当前分组，找不到时再从已加载的新闻中定位。
const readerItems = computed(()=>{
  const groupRows = visibleRows.value[group.value]
  const list = groupRows.some(row=>row.id===articleId.value) ? groupRows : collapseDuplicateNews(items.value)
  return list.map(row=>originalItems.value.get(row.id) ?? row)
})
function articleUrl(key:string,item:NewsItem) {
  return {path:route.path,query:{...route.query,article:item.id,group:key},hash:route.hash,state:{newsReturn:route.path}}
}
watch(title, () => { document.title = `${title.value} — FiReT` }, { immediate: true })
onMounted(() => {
  document.documentElement.classList.add('news-overview-document')
  window.addEventListener('scroll', onScroll, { passive: true })
  window.addEventListener('wheel', interruptScroll, { passive: true })
  window.addEventListener('touchstart', interruptScroll, { passive: true })
  onScroll()
})
onBeforeUnmount(() => {
  cancelAnimationFrame(scrollFrame)
  sectionScroll.cancel()
  window.removeEventListener('scroll', onScroll)
  window.removeEventListener('wheel', interruptScroll)
  window.removeEventListener('touchstart', interruptScroll)
  document.documentElement.classList.remove('news-overview-document')
})
</script>

<template>
  <main id="news-overview-page" data-vue-page="news-overview" class="region-view page-document min-h-screen px-4 pb-24 font-sans sm:px-6 lg:px-10 min-[120rem]:px-24">
    <header class="flex flex-col items-center gap-4 pt-[calc(var(--site-header-height,64px)+48px)] pb-12 text-center lg:pt-[calc(var(--site-header-height,64px)+84px)] lg:pb-16">
      <h1 class="text-[36px]/[44px] font-semibold lg:text-[56px]/[64px]">{{ title }}</h1>
      <p v-if="!listView" class="text-lg font-normal lg:text-[28px]/[36px]">追踪全球市场动态、公司公告和财经快讯。</p>
      <RouterLink v-else to="/news/" class="text-sm"><span class="text-focus">返回新闻首页</span></RouterLink>
    </header>
    <nav v-if="floating && !listView" class="fixed top-[calc(var(--site-header-height,64px)+8px)] left-1/2 z-30 flex -translate-x-1/2 gap-1 rounded-full bg-surface/90 p-2 ring-1 ring-current/20 backdrop-blur-md" aria-label="新闻分区">
      <Primitive v-for="key in sections" :key="key" as="button" :aria-pressed="activeSection === key" class="cursor-pointer rounded-full border-0 px-3 py-2 font-sans text-sm whitespace-nowrap"
        :class="activeSection === key ? 'bg-hovered text-ink' : 'bg-transparent text-ink hover:bg-hovered'" @click="jump(key)">{{ groups[key].title }}</Primitive>
    </nav>
    <div v-if="error" role="alert" class="py-6 text-center">{{ error }}
      <Primitive as="button" class="cursor-pointer border-0 bg-transparent text-focus" @click="load()">重试</Primitive>
    </div>
    <div v-if="busy && !payload" role="status" aria-label="正在加载新闻" class="grid grid-cols-1 gap-6 py-4 sm:grid-cols-2 lg:grid-cols-3">
      <div v-for="n in 9" :key="`news-ov-skel-${n}`" class="flex flex-col gap-3 rounded-2xl border border-solid border-subtle/15 p-5">
        <div class="flex items-center gap-2">
          <SkeletonBlock width="72px" height="12px" radius="4px" />
          <SkeletonBlock width="48px" height="12px" radius="4px" />
        </div>
        <SkeletonBlock width="100%" height="18px" radius="4px" />
        <SkeletonBlock width="80%" height="18px" radius="4px" />
        <SkeletonBlock width="58%" height="13px" radius="4px" />
      </div>
    </div>
    <div v-else-if="payload" class="flex flex-col gap-20">
      <div v-if="payload.warning" role="status">{{ payload.warning }}</div>
      <section v-for="key in visibleGroups" :id="key === 'stories' ? 'top_stories' : groups[key].id" :key="key" class="flex min-w-0 flex-col gap-6">
        <template v-if="key !== 'stories'">
          <h2 v-if="!listView" class="text-2xl font-semibold lg:text-[28px]/8">
            <RouterLink :to="categoryUrl(key)"><span class="hover:text-focus">{{ groups[key].title }} <ChevronRight class="inline-block align-middle" :size="16" aria-hidden="true" /></span></RouterLink>
          </h2>
          <TabsRoot v-if="groups[key].tabs.length" :model-value="selected[key]" @update:model-value="selectTab(key, String($event))">
            <TabsList :aria-label="groups[key].title" class="flex gap-1 overflow-x-auto [scrollbar-width:none]">
              <TabsTrigger v-for="[value,label] in groups[key].tabs" :key="value" :value="value"
                class="h-10 shrink-0 cursor-pointer rounded-lg border-0 bg-transparent px-4 font-sans text-base font-medium text-ink hover:bg-hovered data-[state=active]:bg-hovered">{{ label }}</TabsTrigger>
            </TabsList>
          </TabsRoot>
        </template>
        <NewsCards v-if="visibleRows[key].length" :items="visibleRows[key]" :now="now" :list="listView" :href="item => articleUrl(key,item)" />
        <p v-else class="py-6 text-subtle">{{ busy ? '正在查找更早的报道…' : '已加载的新闻中暂无匹配内容' }}</p>
        <RouterLink :to="flowUrl(key)" class="self-start text-base font-medium"><span class="text-focus">在新闻流中查看全部 <ChevronRight class="inline-block align-middle" :size="16" aria-hidden="true" /></span></RouterLink>
      </section>
      <Primitive v-if="listView && payload.has_more" as="button" :disabled="busy" class="cursor-pointer self-center rounded-lg border-0 bg-hovered px-6 py-3 text-base text-ink" @click="load(true)">{{ busy ? '加载中…' : '加载更多' }}</Primitive>
    </div>
  </main>
  <NewsReaderDialog v-if="articleId" :id="articleId" :items="readerItems"/>
  <SiteFooter />
</template>
