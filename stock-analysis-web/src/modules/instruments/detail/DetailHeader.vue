<script setup lang="ts">
import { computed, ref, watch, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { AvatarRoot, AvatarImage, AvatarFallback, Primitive, PopoverRoot, PopoverTrigger, PopoverContent, PopoverPortal } from 'reka-ui'
import { classificationLink } from '../../stocks/header/header-model'
import { Star, ChevronDown, ChartCandlestick } from '@lucide/vue'
import StockDetailTabs from '../../stocks/header/StockDetailTabs.vue'
import StockHeaderProducts from '../../stocks/header/StockHeaderProducts.vue'
import SkeletonBlock from '../../../components/ui/SkeletonBlock.vue'
import { stockNumber } from '../../stocks/stock-page-model'

const props = defineProps<{
  symbol:string; title:string; exchange:string; logo?:string|null; unit:string; index?:boolean; busy?:boolean
  sector?:string|null; industry?:string|null; status?:'open'|'break'|'closed'|null; delay?:number
  source?:string; stamp?:string|null; price?:number|null; change?:number|null; pct?:number|null
  tabs:readonly (readonly [string,string])[]; active:string
}>()
const route = useRoute()
const market = props.symbol.split(':')[0]!
const code = props.symbol.split(':')[1]!
const hk = market === 'HKEX'
const base = '/symbols/' + props.symbol.replace(':','-') + '/'
const region = {path:'/markets/china/',query:hk?{market:'HKEX'}:{}}
const listing = props.index ? '/markets/indices/quotes-' + (hk?'hk':'cn') + '/' : '/markets/stocks-china/market-movers-all-stocks/' + (hk?'?market=HKEX':'')
// 与全站搜索共用自选列表，兼容原先仅存股票代码的记录。
function readSaved():string[] {
  try {
    const items = JSON.parse(localStorage.getItem('replica-favorites')||'[]')
    return Array.isArray(items)?items:[]
  } catch { return [] }
}
const saved = ref(readSaved())
const matches = (value:string) => [code,props.symbol,props.symbol.replace(':','-')].includes(value)
const favorite = computed(() => Array.isArray(saved.value) && saved.value.some(matches))
function toggle() {
  saved.value = readSaved()
  const entries = saved.value.filter(v=>!matches(v))
  const next = favorite.value ? entries : [...entries,props.symbol]
  try {
    localStorage.setItem('replica-favorites',JSON.stringify(next))
    saved.value = next
  } catch { /* 存储被禁用时不误报收藏成功。 */ }
}
function target(tab:string) {
  return {path:base + (tab ? tab + '/' : ''), query:props.index ? { view:'index', index_symbol:props.symbol, index_name:props.title } : {}}
}
const states = {open:'交易中',break:'午间休市',closed:'已休市'}
// 面包屑与列表页面使用同一分类口径，分类缺失时不显示空层级。
const categories = computed(()=> (['sector','industry'] as const).flatMap(field=>{
  const path=classificationLink(field,props.sector??null,props.industry??null,market)
  return path ? [{path,name:props[field]}] : []
}))
const sign = (n:number) => (n>0?'+':'') + stockNumber(n)
const activeLabel = computed(()=>props.tabs.find(([key])=>key===props.active)?.[1])
const nav = ref<HTMLElement>()
const tabsEnd = ref<HTMLElement>()
const pinned = ref(false)
// 与分区胶囊共用停靠位置。监听页签末端，避免报价浮层遮挡仍可操作的页签。
watch(tabsEnd, (marker, _, cleanup) => {
  if (!marker) return
  const top = (parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--site-header-height')) || 64) + 8
  const observer = new IntersectionObserver(([entry]) => {
    if (entry) pinned.value = !entry.isIntersecting && entry.boundingClientRect.bottom <= top
  }, { rootMargin: `-${top}px 0px 0px` })
  observer.observe(marker)
  cleanup(() => observer.disconnect())
}, { flush: 'post' })
// 页签仅在自身容器内移动，不改变正文的垂直滚动位置。
watch(() => route.fullPath, async () => {
  await nextTick()
  const host = nav.value
  const link = host?.querySelector<HTMLElement>('[aria-current]')
  if (host && link) host.scrollLeft = Math.max(0,link.offsetLeft - host.clientWidth/2 + link.clientWidth/2)
}, { immediate:true })
</script>
<template>
  <nav class="flex flex-wrap gap-2 text-xs leading-5 md:gap-3 md:text-sm text-subtle" aria-label="证券面包屑">
    <RouterLink to="/markets/">市场</RouterLink><span>/</span>
    <RouterLink :to="region">{{ hk?'中国香港':'中国大陆' }}</RouterLink><span>/</span>
    <RouterLink :to="listing">{{ index?'指数':'股票' }}</RouterLink><span>/</span>
    <template v-for="item in categories" :key="item.path"><RouterLink :to="item.path">{{ item.name }}</RouterLink><span>/</span></template>
    <template v-if="active && activeLabel">
      <RouterLink :to="target('')">{{ code }}</RouterLink><span>/</span><span class="opacity-70">{{ activeLabel }}</span>
    </template>
    <span v-else class="opacity-70">{{ code }}</span>
  </nav>
  <header class="mt-7 grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-4 gap-y-3 md:mt-10 md:gap-x-5">
    <AvatarRoot class="grid size-16 place-items-center overflow-hidden rounded-full bg-hovered text-2xl font-bold md:row-span-2 md:size-[150px]">
      <AvatarImage v-if="logo" :src="logo" alt="" class="size-full object-contain"/>
      <AvatarFallback>{{ title[0] }}</AvatarFallback>
    </AvatarRoot>
    <div class="min-w-0 self-end">
      <h1 class="text-[26px] leading-tight font-semibold text-subtle md:text-4xl">{{ title }}</h1>
      <div class="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-subtle">
        <PopoverRoot v-if="index">
          <PopoverTrigger class="flex items-center gap-2 rounded-full border-0 bg-hovered px-2 font-sans text-xs leading-5 text-ink">
            {{ code }} <span>{{ market }}</span><ChevronDown :size="14"/>
          </PopoverTrigger>
          <PopoverPortal><PopoverContent align="start" :side-offset="6" class="region-view z-[6300] grid gap-3 rounded-xl border border-solid border-subtle/20 bg-preview p-4 font-sans text-sm text-ink shadow-lg">
            <strong>{{ exchange }} · {{ code }}</strong>
            <span class="text-subtle">{{ title }} · {{ unit }}</span>
            <RouterLink :to="listing"><span class="text-focus">查看市场指数</span></RouterLink>
          </PopoverContent></PopoverPortal>
        </PopoverRoot>
        <StockHeaderProducts v-else :symbol="symbol" :market="market" :exchange="exchange" :currency="unit"/>
        <span v-if="status" class="flex items-center gap-1 rounded-full bg-hovered px-2 leading-5">
          <span class="rounded-full" :class="status==='open'?'size-2 bg-fall':'h-1 w-2 bg-subtle'"/>{{ states[status] }}
        </span>
        <span v-if="delay && delay>0" class="rounded-full bg-lag/15 px-2 leading-5 text-lag">延时 {{ delay }} 分钟</span>
      </div>
    </div>
    <Primitive as="button" type="button" @click="toggle" :aria-pressed="favorite" :aria-label="favorite?'移出自选股':'加入自选股'"
      class="grid size-10 place-items-center rounded-xl border border-solid border-subtle/25 bg-transparent text-subtle hover:bg-hovered aria-pressed:text-focus md:row-span-2">
      <Star :size="19" :fill="favorite?'currentColor':'none'"/>
    </Primitive>
    <div class="col-span-3 self-start md:col-span-1 md:col-start-2">
      <template v-if="busy && price == null">
        <div class="flex flex-wrap items-baseline gap-3 py-1" aria-hidden="true">
          <SkeletonBlock width="142px" height="36px" radius="8px" />
          <SkeletonBlock width="84px" height="22px" radius="6px" />
        </div>
        <div class="pt-2"><SkeletonBlock width="180px" height="14px" radius="4px" /></div>
      </template>
      <template v-else>
        <div class="flex flex-wrap items-baseline gap-x-3">
          <span class="flex items-baseline gap-1"><strong class="text-[30px] leading-tight font-semibold text-subtle md:text-4xl">{{ stockNumber(price) }}</strong><span class="text-sm text-subtle">{{ unit }}</span></span>
          <span v-if="pct!=null" class="flex gap-2 text-base font-semibold md:text-lg" :class="pct>0?'text-fall':pct<0?'text-rise':'text-subtle'">
            <span v-if="change!=null">{{ sign(change) }}</span>{{ sign(pct) }}%
          </span>
        </div>
        <p class="pt-1 text-sm text-subtle">{{ [source,stamp?.slice(0,19).replace('T',' ')].filter(Boolean).join(' · ') || '暂无可用报价' }}</p>
      </template>
    </div>
  </header>
  <StockDetailTabs v-if="!index" id="symbol-page-tabs" :slug="symbol.replace(':','-')" :tab="active"/>
  <nav v-else id="symbol-page-tabs" ref="nav" class="relative mt-7 flex gap-1 md:mt-8 overflow-x-auto border-0 border-b border-solid border-subtle/25 pb-1 [scrollbar-width:none]" aria-label="证券页面">
    <RouterLink v-for="[key,label] in tabs" :key="key" :to="target(key)" :aria-current="key===active?'page':undefined"
      class="rounded-lg px-2.5 py-1.5 font-semibold whitespace-nowrap hover:bg-hovered aria-[current=page]:bg-hovered">
      <span :class="key===active?'text-ink':'text-subtle'">{{ label }}</span>
    </RouterLink>
  </nav>
  <div ref="tabsEnd" aria-hidden="true"></div>
  <!-- 浮动报价直接读取页头行情，切换图表周期时保持报价口径一致。 -->
  <aside class="quote-capsule" :class="{ pinned: pinned && price!=null }" :inert="!pinned || price==null" aria-label="浮动行情">
    <div class="flex min-w-0 items-center gap-2 overflow-hidden whitespace-nowrap font-semibold text-subtle">
      <AvatarRoot class="grid size-6 shrink-0 place-items-center overflow-hidden rounded-full bg-hovered text-xs">
        <AvatarImage v-if="logo" :src="logo" alt="" class="size-full object-contain"/>
        <AvatarFallback>{{ title[0] }}</AvatarFallback>
      </AvatarRoot>
      <span>{{ code }}</span>
      <span v-if="status" role="img" :aria-label="states[status]" class="size-2 shrink-0 rounded-full" :class="status==='open'?'bg-fall':'bg-subtle'"/>
      <span>{{ stockNumber(price) }}<sup v-if="index || (delay && delay>0)" class="ml-0.5 text-[10px] text-lag" aria-label="延时">D</sup>
        <span class="ml-0.5 text-xs font-normal">{{ index?'POINT':unit }}</span>
      </span>
      <span v-if="pct!=null" class="flex gap-2" :class="pct>0?'text-fall':pct<0?'text-rise':'text-subtle'">
        <span v-if="change!=null">{{ sign(change) }}</span>{{ sign(pct) }}%
      </span>
    </div>
    <RouterLink :to="{path:'/chart/',query:{symbol}}" class="quote-link">
      <ChartCandlestick :size="16"/>在超级图表上查看
    </RouterLink>
  </aside>
</template>
<style scoped>
/* 与页面正文对齐，沿用分区胶囊的半透明背景和上下滑动动画。 */
.quote-capsule {
  position: fixed;
  z-index: 100;
  top: calc(var(--site-header-height,64px) + 8px);
  inset-inline: 0;
  margin-inline: auto;
  width: min(1920px, 100% - 80px);
  box-sizing: border-box;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 11px;
  border: 1px solid #ebebeb;
  border-radius: 36px;
  background: rgb(255 255 255 / 60%);
  backdrop-filter: blur(6px);
  opacity: 0;
  visibility: hidden;
  transform: translateY(-72px);
  pointer-events: none;
  transition: transform .5s ease-in-out, opacity .5s ease-in-out, visibility .5s;
}
.quote-capsule.pinned { opacity: 1; visibility: visible; transform: none; pointer-events: auto }
.quote-link {
  display: inline-flex;
  align-items: center;
  flex: none;
  gap: 5px;
  height: 28px;
  padding-inline: 11px;
  border-radius: 14px;
  font-size: 14px;
  background: #222;
  color: white;
}
.quote-link:hover { opacity: .85 }
:root[data-theme=dark] .quote-capsule { background: rgb(0 0 0 / 60%); border-color: #303030 }
:root[data-theme=dark] .quote-link { background: #f2f2f2; color: black }
@media (prefers-reduced-motion: reduce) { .quote-capsule { transition: none } }
</style>
