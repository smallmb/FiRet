<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue'
import { CirclePlus, X } from '@lucide/vue'
import { Primitive, DialogRoot, DialogPortal, DialogOverlay, DialogContent, DialogTitle, DialogDescription, DialogClose, DialogTrigger, ToggleGroupRoot, ToggleGroupItem } from 'reka-ui'
import { createChart, LineSeries, ColorType, type UTCTimestamp } from 'lightweight-charts'
import MarketRail from '../../market/region/MarketRail.vue'
import StockIdentity from '../../market/region/StockIdentity.vue'
import { stockPath, percent } from '../../market/site/market-site-api'
import type { RegionQuote } from '../../market/region/api'
import { indexQuoteRow, type IndexQuote } from '../../market/index-quote-api'
import { stockNumber } from '../../stocks/stock-page-model'
import type { StockBar, StockProfile } from '../../stocks/types'
import { compareCloses, peerHistory, stockPeers } from './comparison'

const props=defineProps<{symbol:string;title:string;daily:StockBar[];profile?:StockProfile;quoteTime?:string|null;indices?:IndexQuote[]}>()
const stocks=shallowRef<RegionQuote[]>([])
const error=ref(''),loading=ref(false)
const candidates=computed(()=>props.indices?.filter(row=>row.symbol!==props.symbol).map(row=>({
  ...row,market_status:row.market_status??undefined,currency:'点',logo_url:indexQuoteRow(row).logo,as_of:row.as_of??undefined
}))??stocks.value)
const heading=computed(()=>props.indices||props.profile?.industry?'同行比较':'同板块比较')
// 行情轮询会替换整个资料对象，只在证券、行业或报价时刻变化时更新同行。
watch([()=>props.symbol,()=>props.profile?.sector,()=>props.profile?.industry,()=>props.quoteTime],async([symbol,sector,industry],_,cleanup)=>{
  if(!industry&&!sector)return
  const controller=new AbortController()
  cleanup(()=>controller.abort())
  loading.value=!stocks.value.length
  error.value=''
  try{stocks.value=await stockPeers(symbol,sector??null,industry??null,controller.signal)}
  catch{if(!controller.signal.aborted)error.value='同行行情暂不可用'}
  finally{if(!controller.signal.aborted)loading.value=false}
},{immediate:true})

const open=ref(false),search=ref(''),selected=ref(''),days=ref('60')
const peer=computed(()=>candidates.value.find(row=>row.symbol===selected.value))
const matches=computed(()=>candidates.value.filter(row=>(row.name+row.symbol).toUpperCase().includes(search.value.trim().toUpperCase())))
const other=shallowRef<StockBar[]>([])
const points=computed(()=>compareCloses(props.daily,other.value,Number(days.value)))
const last=computed(()=>points.value.at(-1))
const host=ref<HTMLElement>(),busy=ref(false),failed=ref(false)
function choose(symbol:string){selected.value=symbol;open.value=true}
watch(open,value=>{if(!value){selected.value='';search.value=''}})
// 切换比较对象时取消上一个请求，防止滞后返回的数据串到另一只证券。
watch(selected,async(symbol,_,cleanup)=>{
  other.value=[]
  if(!symbol)return
  const controller=new AbortController()
  const {signal}=controller
  cleanup(()=>controller.abort())
  busy.value=true
  failed.value=false
  try{
    const result=await peerHistory(symbol,!!props.indices,signal)
    if(!signal.aborted)other.value=result
  }catch{if(!signal.aborted)failed.value=true}
  finally{if(!signal.aborted)busy.value=false}
})
watch([host,points],([el,rows],_,cleanup)=>{
  if(!el||!rows.length)return
  const chart=createChart(el,{autoSize:true,layout:{background:{type:ColorType.Solid,color:'transparent'},textColor:getComputedStyle(el).color},
    grid:{vertLines:{visible:false},horzLines:{color:'#88888822'}},timeScale:{borderVisible:false},rightPriceScale:{borderVisible:false}})
  for(const key of ['left','right'] as const){
    const line=chart.addSeries(LineSeries,{color:key==='left'?'#478aff':'#e89421',lineWidth:2,priceFormat:{type:'percent'},priceLineVisible:false})
    line.setData(rows.map(row=>({time:row.time as UTCTimestamp,value:row[key]})))
  }
  chart.timeScale().fitContent()
  cleanup(()=>chart.remove())
},{flush:'post'})
</script>
<template>
  <section v-if="loading||error||candidates.length" class="mb-14 min-w-0 md:mb-20">
    <DialogRoot v-model:open="open">
      <div class="flex items-center justify-between">
        <h2 class="text-xl font-semibold text-subtle">{{ heading }}</h2>
        <DialogTrigger v-if="candidates.length" class="flex items-center gap-2 rounded-lg border border-solid border-subtle/25 bg-transparent px-3 py-2 font-sans text-sm text-subtle hover:bg-hovered">
          <CirclePlus :size="16"/>选择以比较
        </DialogTrigger>
      </div>
      <p v-if="loading||error" role="status" class="pt-4">{{ error||'加载中…' }}</p>
      <MarketRail v-else label="同行证券">
        <div v-for="row in candidates.slice(0,16)" :key="row.symbol"
          class="relative w-60 shrink-0 rounded-2xl border border-solid border-subtle/20 hover:bg-hovered md:w-[calc((100cqw-64px)/3)] lg:w-[calc((100cqw-96px)/4)] min-[90rem]:w-[calc((100cqw-128px)/5)]">
          <RouterLink :to="indices?{path:stockPath(row.symbol),query:{view:'index',index_symbol:row.symbol,index_name:row.name}}:stockPath(row.symbol)"
            class="flex h-[146px] flex-col justify-between p-4">
            <span class="pr-8"><StockIdentity :row="row" trend/></span>
            <span class="text-base text-ink">{{ stockNumber(row.price) }} <small class="text-xs">{{ row.currency }}</small></span>
            <span class="flex items-center justify-between text-sm" :class="!row.change_percent?'text-subtle':row.change_percent>0?'text-fall':'text-rise'">
              {{ percent(row.change_percent) }} <small class="text-xs text-subtle">{{ row.as_of?.slice(0,10) }}</small>
            </span>
          </RouterLink>
          <Primitive as="button" :aria-label="'对比'+row.name" @click="choose(row.symbol)"
            class="absolute top-4 right-3 grid size-9 place-items-center rounded-full border-0 bg-transparent text-subtle hover:text-focus">
            <CirclePlus :size="22" :stroke-width="1.3"/>
          </Primitive>
        </div>
      </MarketRail>
      <DialogPortal>
        <DialogOverlay class="fixed inset-0 z-[6200] bg-black/60"/>
        <DialogContent class="region-view fixed top-1/2 left-1/2 z-[6201] max-h-[85dvh] w-[min(760px,94vw)] -translate-x-1/2 -translate-y-1/2 overflow-auto rounded-2xl border border-solid border-subtle/25 bg-preview p-5 font-sans text-ink md:p-8">
          <div class="flex items-center justify-between">
            <DialogTitle class="text-xl font-semibold">{{ title }} · {{ heading }}</DialogTitle>
            <DialogClose class="grid size-9 place-items-center rounded-lg border-0 bg-transparent text-subtle hover:bg-hovered" aria-label="关闭比较"><X :size="20"/></DialogClose>
          </div>
          <DialogDescription class="py-3 text-sm text-subtle">{{ peer?'以区间首个共同交易日收盘价为基准，按不复权日线比较。':'选择要比较的证券' }}</DialogDescription>
          <template v-if="!peer">
            <Primitive as="input" type="search" :value="search" @input="search=($event.target as HTMLInputElement).value" aria-label="搜索同行证券" placeholder="搜索名称或代码" class="mb-3 w-full rounded-lg border-0 bg-hovered p-3 font-sans text-ink"/>
            <Primitive v-for="row in matches" :key="row.symbol" as="button" @click="choose(row.symbol)" class="flex w-full justify-between rounded-lg border-0 bg-transparent p-3 font-sans text-base text-ink hover:bg-hovered">
              {{ row.name }}<span class="text-subtle">{{ row.symbol }}</span>
            </Primitive>
            <p v-if="!matches.length">未找到匹配的证券</p>
          </template>
          <template v-else>
            <div class="flex flex-wrap items-center justify-between gap-2">
              <ToggleGroupRoot type="single" :model-value="days" @update:model-value="v=>{if(v)days=String(v)}">
                <ToggleGroupItem v-for="n in [20,60,120,250]" :key="n" :value="String(n)" class="rounded-lg border-0 bg-transparent px-2 py-2 font-sans text-subtle data-[state=on]:bg-hovered data-[state=on]:text-ink">{{ n }}日</ToggleGroupItem>
              </ToggleGroupRoot>
              <Primitive as="button" @click="selected=''" class="border-0 bg-transparent font-sans text-focus">更换证券</Primitive>
            </div>
            <template v-if="last">
              <div class="flex flex-wrap gap-4 py-4 font-semibold"><span class="text-[#478aff]">{{ title }} {{ percent(last.left) }}</span><span class="text-[#e89421]">{{ peer.name }} {{ percent(last.right) }}</span></div>
              <div ref="host" class="h-[300px] text-subtle"/>
              <p class="pt-2 text-xs text-subtle">共 {{ points.length }} 个交易日 · 截至 {{ new Date(last.time*1000).toISOString().slice(0,10) }}</p>
            </template>
            <p v-else role="status" class="py-10 text-center">{{ busy?'加载中…':failed?'比较行情暂不可用':'没有足够的共同交易日' }}</p>
          </template>
        </DialogContent>
      </DialogPortal>
    </DialogRoot>
  </section>
</template>
