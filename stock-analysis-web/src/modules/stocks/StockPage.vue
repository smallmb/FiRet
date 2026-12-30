<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { useRoute } from 'vue-router'
import { Primitive } from 'reka-ui'
import { getStockPage, getPageQuote, type StockPageBundle } from './stock-page-api'
import { stockHeaderTabs } from './header/header-model'
import StockOverview from './StockOverview.vue'
import StockDocuments from './StockDocuments.vue'
import StockNews from './StockNews.vue'
import StockFinancials from './StockFinancials.vue'
import StockTechnicals from './StockTechnicals.vue'
import DetailSeasonals from '../instruments/detail/DetailSeasonals.vue'
import StockForecast from './StockForecast.vue'
import DetailHeader from '../instruments/detail/DetailHeader.vue'
import PeerComparison from '../instruments/detail/PeerComparison.vue'
import DetailChart from '../instruments/detail/DetailChart.vue'
import { sessionPoints, useHistory } from '../instruments/detail/useHistory'
import RegionFooter from '../market/region/RegionFooter.vue'
import SkeletonBlock from '../../components/ui/SkeletonBlock.vue'
import { useCopilotInstrument } from '../copilot/copilot-state'

const props = defineProps<{symbol?:string}>()
const route = useRoute()
const symbol = props.symbol ?? String(route.params.symbol).replace('-',':')
const tab = computed(()=>String(route.params.tab||''))
const active = computed(()=>tab.value.startsWith('financials-')?'financials-overview':tab.value)
const bundle = shallowRef<StockPageBundle>()
const state = useHistory(symbol,false)
const profile = computed(()=>bundle.value?.detail.profile)
const exchangeNames: Record<string,string> = {SSE:'上海证券交易所', SZSE:'深圳证券交易所', BSE:'北京证券交易所', HKEX:'香港交易所'}
const exchangeName = computed(()=>exchangeNames[symbol.split(':')[0]!] || profile.value?.exchange || '')
const title = computed(()=>profile.value?.name || symbol.split(':')[1]!)
useCopilotInstrument(symbol, computed(() => profile.value?.name || ''), 'stock')
const busy = ref(true)
const error = ref(false)
const controller = new AbortController()
const {signal} = controller

// 报价缺失时只显示明确标注日期的真实收盘值，不把历史成交伪装成当天报价。
const display = computed(()=>{
  const q = bundle.value?.detail.quote
  const last = state.daily.value.at(-1)
  // 仅在后端已发布的同日分时价格比快照更新时接替页头，涨跌以该交易日昨收为基准。
  const session = state.minute.value
  const point = sessionPoints(session).at(-1)
  const previous = session?.previous_close
  if (point && session?.session_date === String(point.time).slice(0,10)
      && (!last || session.session_date >= String(last.time))
      && (!q?.as_of || Date.parse(String(point.time)) > Date.parse(q.as_of))) {
    const change = previous && previous > 0 ? point.close - previous : null
    return {price:point.close, change, pct:change!=null && previous ? change/previous*100 : null,
      stamp:String(point.time), source:session.bars.length?'延时分时':'延时采样'}
  }
  if(q?.price!=null && (!last || !q.as_of || q.as_of.slice(0,10)>=String(last.time))) {
    return {price:q.price,change:q.change,pct:q.change_percent,stamp:q.as_of,source:'延时报价'}
  }
  const close=bundle.value?.detail.published_close
  if(close?.price!=null && close.as_of && close.currency===profile.value?.currency && (!last||close.as_of.slice(0,10)>=String(last.time))){
    return {price:close.price,change:close.change,pct:close.change_percent,stamp:close.as_of,source:['最近收盘',close.provider].filter(Boolean).join(' · ')}
  }
  if (!last) return {}
  const prev = state.daily.value.at(-2)?.close
  return {price:last.close,change:prev?last.close-prev:null,pct:prev?(last.close/prev-1)*100:null,stamp:String(last.time),source:'最近收盘 · 不复权'}
})
async function load() {
  busy.value=true
  error.value=false
  try {
    const result=await getStockPage(symbol,signal)
    if(signal.aborted)return
    if(result.detail.profile.symbol!==symbol)throw new Error('证券身份不匹配')
    bundle.value=result
    document.title=title.value+' · '+symbol+' — FiReT'
  } catch (err) {
    if (!signal.aborted) {
      console.warn('[StockPage] Failed to load stock page:', err)
      error.value = true
    }
  }
  finally { if(!signal.aborted)busy.value=false }
}
let refreshing=false
async function refresh() {
  if(document.hidden||!bundle.value||refreshing)return
  refreshing=true
  try {
    const result=await getPageQuote(symbol,signal)
    if(!signal.aborted&&result.data?.profile.symbol===symbol)bundle.value={...bundle.value,detail:result.data}
  } catch (err) {
    if (!signal.aborted) console.warn('[StockPage] Background quote refresh failed:', err)
  }
  finally {refreshing=false}
}
void load()
const timer=setInterval(refresh,60000)
onMounted(()=>document.addEventListener('visibilitychange',refresh))
onBeforeUnmount(()=>{controller.abort();clearInterval(timer);document.removeEventListener('visibilitychange',refresh)})
</script>
<template>
  <main class="region-view native-stock-page mx-auto min-h-dvh max-w-[2000px] bg-surface px-4 pt-[calc(var(--site-header-height,64px)+24px)] md:pt-[calc(var(--site-header-height,64px)+38px)] pb-20 font-sans text-ink tabular-nums md:px-8 xl:px-10"
    data-vue-page="stock" :data-stock-symbol="symbol" :aria-busy="busy">
    <DetailHeader v-bind="display" :busy="busy" :symbol="symbol" :title="title" :logo="profile?.logo_url" :unit="profile?.currency||(symbol.startsWith('HKEX:')?'HKD':'CNY')"
      :sector="profile?.sector" :industry="profile?.industry" :status="bundle?.detail.quote.market_status"
      :delay="bundle?.detail.quote.delay_minutes" :exchange="exchangeName" :tabs="stockHeaderTabs" :active="active"/>
    <div class="stock-tab-content mt-8 min-w-0 md:mt-12">
      <p v-if="error" role="alert">股票资料暂不可用 <Primitive as="button" @click="load" class="border-0 bg-transparent text-focus">重试</Primitive></p>
      <DetailChart v-if="!tab" :symbol="symbol" :name="title" :state="state"/>
      <PeerComparison v-if="!tab&&profile" :profile="profile" :quote-time="bundle?.detail.quote.as_of" :title="title" :daily="state.daily.value" :symbol="symbol"/>
      <StockNews v-if="tab==='news'" :symbol="symbol"/>
      <StockDocuments v-else-if="tab==='documents'" :symbol="symbol" :reports="bundle?.reports ?? []"/>
      <StockTechnicals v-else-if="tab==='technicals'" :symbol="symbol"/>
      <section v-else-if="tab==='seasonals'">
        <h2 class="text-xl font-semibold md:text-[28px]">季节性</h2>
        <DetailSeasonals :daily="state.daily.value" :busy="state.busy.value"/>
      </section>
      <StockForecast v-else-if="tab==='forecast-price-target'" :symbol="symbol"/>
      <div v-else-if="busy" class="mt-8 grid gap-6 md:grid-cols-2" role="status" aria-label="正在加载股票资料">
        <div v-for="card in 4" :key="`stock-skel-${card}`" class="rounded-2xl border border-solid border-subtle/15 p-5 space-y-3">
          <SkeletonBlock width="128px" height="18px" />
          <SkeletonBlock width="100%" height="14px" />
          <SkeletonBlock width="88%" height="14px" />
          <SkeletonBlock width="72%" height="14px" />
        </div>
      </div>
      <template v-else-if="bundle">
        <StockFinancials v-if="tab.startsWith('financials-')" :bundle="bundle"/>
        <StockOverview v-else-if="!tab" :symbol="symbol" :title="title" :bundle="bundle">
          <template #seasonals><DetailSeasonals :daily="state.daily.value" :busy="state.busy.value" compact/></template>
        </StockOverview>
        <p v-else role="status">该证券暂未提供此栏目</p>
      </template>
    </div>
  </main>
  <RegionFooter/>
</template>
