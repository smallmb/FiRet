<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Primitive } from 'reka-ui'
import { useHistory } from './useHistory'
import DetailHeader from './DetailHeader.vue'
import PeerComparison from './PeerComparison.vue'
import DetailChart from './DetailChart.vue'
import IndexInformation from './IndexInformation.vue'
import IndexTechnicals from './IndexTechnicals.vue'
import IndexNews from './IndexNews.vue'
import IndexMembers from './IndexMembers.vue'
import DetailSeasonals from './DetailSeasonals.vue'
import RegionFooter from '../../market/region/RegionFooter.vue'
import BreadthPanel from '../../market/region/BreadthPanel.vue'
import type { Breadth } from '../../market/region/api'
import SectionLink from '../../../components/ui/SectionLink.vue'
import SkeletonBlock from '../../../components/ui/SkeletonBlock.vue'
import { getRegionalIndices, indexQuoteRow, type IndexQuote } from '../../market/index-quote-api'
import { marketData } from '../../market/site/market-site-api'
import { requestRaw } from '../../../platform/http'
import type { Member } from './member-model'
import type { ReaderNewsItem } from '../../news/reader-types'
import { useCopilotInstrument } from '../../copilot/copilot-state'

interface Composition {
  symbol:string; as_of:string|null; members:Member[]
  breadth:(Breadth & {constituent_date?:string})|null
}
const props = defineProps<{symbol:string}>()
const route = useRoute()
const [exchange,code] = props.symbol.split(':')
const market = exchange==='HKEX'?'HKEX':'CN'
const exchanges:Record<string,string> = {SSE:'上海证券交易所',SZSE:'深圳证券交易所',CSI:'中证指数',CNI:'国证指数',HKEX:'香港交易所',BSE:'北京证券交易所'}
const tabs = [['','概览'],['news','新闻'],['technicals','技术指标'],['seasonals','季节性'],['components','成分']] as const
const tab = computed(()=>String(route.params.tab||''))
const overview = computed(()=>!tab.value)
const history=useHistory(props.symbol,true)
const indices=shallowRef<IndexQuote[]>([])
const quote=shallowRef<IndexQuote & {provider?:string;source_name?:string}>()
const composition=shallowRef<Composition>()
const breadth=computed(()=>composition.value?.breadth)
const articles=shallowRef<ReaderNewsItem[]>([])
const failed=ref<string[]>([])
const busy=ref(false)
const title=computed(()=>quote.value?.name||String(route.query.index_name||code))
useCopilotInstrument(props.symbol, title, 'index')
const logo=computed(()=>quote.value && indexQuoteRow(quote.value).logo)
const link=(key:string)=>({path:'/symbols/'+props.symbol.replace(':','-')+'/'+key+'/',query:{view:'index',index_symbol:props.symbol,index_name:title.value}})
const daily=computed(()=>history.daily.value)
const recent=computed(()=>daily.value.at(-1))

// 指数报价和历史图表各用自己的时点，切换周期不会改写页头。
const display=computed(()=>{
  const q=quote.value
  if(q?.price!=null)return {price:q.price,pct:q.change_percent,change:q.change,source:q.provider,stamp:q.as_of}
  if(!recent.value)return {}
  return {price:recent.value.close,stamp:String(recent.value.time),source:'最近收盘'}
})
const controller=new AbortController()
const {signal}=controller
async function refresh() {
  if(busy.value)return
  busy.value=true
  const errors:string[]=[]
  await Promise.all([
    getRegionalIndices(market,signal).then(result=>{
      indices.value=result.data.indices
      const row=result.data.indices.find(item=>item.symbol===props.symbol)
      if(row)quote.value=row
    }).catch(()=>errors.push('指数报价')),
    marketData<Composition>('indices/'+encodeURIComponent(props.symbol)+'/constituents',{include_quotes:true},signal)
      .then(value=>{if(value.symbol===props.symbol)composition.value=value}).catch(()=>errors.push('成分与广度')),
    requestRaw<{items:ReaderNewsItem[]}>({url:'/indices/'+encodeURIComponent(props.symbol)+'/news',signal}).then(({data})=>{articles.value=data.items||[]}).catch(()=>errors.push('新闻')),
  ])
  if(!signal.aborted){failed.value=errors;busy.value=false}
}
watch(title,name=>{document.title=name+' · '+props.symbol+' — FiReT'},{immediate:true})
void refresh()
const timer=window.setInterval(()=>{if(!document.hidden)void refresh()},60000)
onBeforeUnmount(()=>{controller.abort();clearInterval(timer)})
</script>
<template>
  <main data-vue-page="index-detail" :data-symbol="symbol" class="region-view mx-auto min-h-dvh max-w-[2000px] bg-surface px-4 pt-[calc(var(--site-header-height,64px)+24px)] md:pt-[calc(var(--site-header-height,64px)+38px)] pb-20 font-sans text-ink tabular-nums md:px-8 xl:px-10">
    <DetailHeader index v-bind="display" :busy="busy" :symbol="symbol" :title="title" :exchange="exchanges[exchange!]||exchange!" :logo="logo" unit="点" :status="quote?.market_status" :tabs="tabs" :active="tab"/>
    <p v-if="failed.length" role="status" class="pt-4 text-sm text-subtle">{{ failed.join('、') }}刷新失败
      <Primitive as="button" @click="refresh" class="border-0 bg-transparent text-focus">重试</Primitive>
    </p>
    <div class="mt-8 min-w-0 text-subtle md:mt-12">
      <DetailChart v-if="overview" :name="title" :state="history" :symbol="symbol" index/>
      <PeerComparison v-if="overview" :indices="indices" :title="title" :daily="daily" :symbol="symbol"/>
      <div class="grid min-w-0 grid-cols-1 gap-14 md:gap-20">
        <section v-if="overview">
          <SectionLink small :title="title+'市场广度'"/>
          <BreadthPanel v-if="breadth" :data="breadth" :index-name="title"/>
          <div v-else-if="busy" class="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2" role="status" aria-label="正在加载指数市场广度">
            <div v-for="n in 4" :key="`idx-b-skel-${n}`" class="rounded-2xl border border-solid border-subtle/15 p-5 space-y-4">
              <SkeletonBlock width="130px" height="18px" />
              <SkeletonBlock width="100%" height="140px" radius="12px" />
            </div>
          </div>
          <p v-else role="status" class="pt-5">暂无该指数成分股的广度统计</p>
          <RouterLink v-if="composition?.members.length" :to="link('components')" class="mt-6 inline-block"><span class="font-semibold text-focus">查看全部成分股 ›</span></RouterLink>
        </section>
        <IndexInformation v-if="overview" :exchange="exchanges[exchange!]||exchange!" :symbol="symbol" :daily="daily"/>
        <IndexNews v-if="overview||tab==='news'" :items="articles" :busy="busy" :compact="overview" :to="link('news')"/>
        <section v-if="overview||tab==='technicals'">
          <SectionLink small title="技术指标" :to="overview?link('technicals'):undefined"/>
          <IndexTechnicals :daily="daily" :busy="history.busy.value"/>
        </section>
        <section v-if="overview||tab==='seasonals'" class="min-w-0">
          <SectionLink small title="季节性" :to="overview?link('seasonals'):undefined"/>
          <DetailSeasonals :daily="daily" :compact="overview" :busy="history.busy.value"/>
        </section>
        <section v-if="overview||tab==='components'">
          <SectionLink small :title="overview?'成分股':'指数公司'" :to="overview?link('components'):undefined"/>
          <IndexMembers v-if="composition" :members="composition.members" :stamp="composition.as_of" :compact="overview"/>
          <div v-else-if="busy" class="mt-5 space-y-3" role="status" aria-label="正在加载成分股数据">
            <div v-for="n in 6" :key="`idx-m-skel-${n}`" class="flex items-center justify-between gap-4 border-0 border-b border-solid border-subtle/15 py-3">
              <div class="flex items-center gap-3">
                <SkeletonBlock circle width="32px" />
                <SkeletonBlock width="120px" height="15px" />
              </div>
              <SkeletonBlock width="76px" height="15px" />
            </div>
          </div>
          <p v-else class="pt-4">暂无成分股数据</p>
          <RouterLink v-if="overview&&composition?.members.length" :to="link('components')" class="mt-6 inline-block font-semibold text-focus">查看全部 {{ composition.members.length }} 只成分股 ›</RouterLink>
        </section>
        <p v-if="!tabs.some(([key])=>key===tab)">该指数暂未提供此栏目</p>
      </div>
    </div>
  </main>
  <RegionFooter/>
</template>
