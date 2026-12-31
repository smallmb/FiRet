<script setup lang="ts">

import { computed, ref } from 'vue'
import { Primitive, ToggleGroupRoot, ToggleGroupItem, DialogRoot, DialogContent, DialogTitle } from 'reka-ui'
import { Camera, Maximize, Minimize, ChartArea, ChartCandlestick } from '@lucide/vue'
import { stockNumber } from '../../stocks/stock-page-model'
import { toChartTime } from '../../market/chart-time'
import SessionAxis from '../../market/SessionAxis.vue'
import PriceCanvas from './PriceCanvas.vue'
import { sessionPoints, type HistoryState } from './useHistory'

const props = defineProps<{ symbol:string; name:string; index?:boolean; state:HistoryState }>()
const {history,minute,busy,error,mode,load} = props.state
const intradayRows = computed(()=>sessionPoints(minute.value))
const sampleRange = computed(()=>{
  const rows=intradayRows.value
  if(minute.value?.bars.length||!rows.length)return ''
  if(rows.length===1)return String(rows[0]!.time).slice(11,16)
  return String(rows[0]!.time).slice(11,16)+'–'+String(rows.at(-1)!.time).slice(11,16)
})
const period = ref('1天')
const candles = ref(false)
const expanded = ref(false)
const chart = ref<InstanceType<typeof PriceCanvas>>()
const ranges = [['1天',0],['5天',0],['1个月',1],['3个月',3],['6个月',6],['年初至今',0],['1年',12],['5年',60],['10年',120],['全部',0]] as const
// 等待分时数据时保持用户所选周期，不自动切换到月线。
const windows = computed(()=>ranges.map(([title,months])=>{
  const rows = history.value
  const last = rows.at(-1)
  const epoch = toChartTime(last?.time)
  const start = new Date(typeof epoch === 'number' ? epoch*1000 : epoch)
  const cutoffDay = start.getUTCDate()
  if (months) {
    start.setUTCMonth(start.getUTCMonth()-months,1)
    const end = new Date(start)
    end.setUTCMonth(end.getUTCMonth()+1,0)
    start.setUTCDate(Math.min(cutoffDay,end.getUTCDate()))
  } else if(title==='年初至今') start.setUTCMonth(0,1)
  const offset = title==='5天' ? Math.max(0,rows.length-5) : title==='全部' ? 0 : rows.findIndex(row=>{
    const t = toChartTime(row.time)
    return (typeof t==='number'?t*1000:Date.parse(t))>=start.getTime()
  })
  const clampedOffset = Math.max(0, offset < 0 ? 0 : offset)
  const bars = title==='1天' ? intradayRows.value : rows.slice(clampedOffset)
  const before = title==='1天' ? minute.value?.previous_close : title==='全部' ? rows[0]?.close : rows[clampedOffset-1]?.close
  const close = bars.at(-1)?.close
  const range = title==='1天' || !rows.length ? undefined : { from: clampedOffset, to: Math.max(clampedOffset, rows.length - 1) }
  return {title,bars,before,range,pct:before && close!=null?(close/before-1)*100:null}
}))
const selected = computed(()=>windows.value.find(w=>w.title===period.value))
const rows = computed(()=>selected.value?.bars ?? [])
const canvasRows = computed(()=>intraday.value ? rows.value : history.value)
const intraday = computed(()=>period.value==='1天')
const ohlc = computed(()=>(!intraday.value || minute.value?.ohlc_available!==false) && rows.value.length>0 && rows.value.every(b=>b.open!=null && [b.open,b.high,b.low].every(Number.isFinite)))
function choose(value:string) {
  if(value==='1天' && mode.value!=='none') void load('none')
  period.value = value
}
function adjust(value:string){
  if(intraday.value && value!=='none') period.value='1个月'
  void load(value)
}
</script>
<template>
  <DialogRoot v-model:open="expanded">
    <Teleport to="body" :disabled="!expanded">
      <component :is="expanded ? DialogContent : 'section'" :aria-describedby="undefined"
        class="region-view flex min-w-0 flex-col bg-surface font-sans text-subtle tabular-nums"
        :class="expanded?'fixed inset-0 z-[6100] overflow-y-auto p-4 md:p-8':'mb-10'">
        <DialogTitle v-if="expanded" class="text-xl font-semibold">{{ name }}</DialogTitle>
        <div class="mb-3 flex flex-wrap items-center gap-x-3 gap-y-2">
          <ToggleGroupRoot v-if="!index" type="single" aria-label="复权方式" :model-value="mode" @update:model-value="v=>{if(v)adjust(String(v))}">
            <ToggleGroupItem v-for="[key,label] in [['none','不复权'],['qfq','前复权'],['hfq','后复权']] as const" :key="key" :value="key"
              class="rounded-lg border-0 bg-transparent p-2 font-sans text-sm text-subtle hover:bg-hovered data-[state=on]:bg-hovered data-[state=on]:text-ink">{{ label }}</ToggleGroupItem>
          </ToggleGroupRoot>
          <span v-if="intraday && sampleRange" class="text-xs text-subtle" role="status">采样报价 · {{ sampleRange }}</span>
          <div class="ml-auto flex gap-2">
            <Primitive :data-cursor-hint="type&&!ohlc?'当前时段没有完整开高低收数据':type?'蜡烛图':'面积图'" :aria-description="type&&!ohlc?'当前时段没有完整开高低收数据':type?'蜡烛图':'面积图'" v-for="type in [false,true]" :key="String(type)" as="button" type="button" :aria-label="type?'蜡烛图':'面积图'" :aria-pressed="candles && ohlc ? type : !type"
              class="grid size-9 place-items-center rounded-lg border border-solid border-subtle/30 bg-transparent text-ink hover:bg-hovered aria-pressed:bg-hovered disabled:opacity-40"
 :disabled="type&&!ohlc" @click="candles=type"><component :is="type?ChartCandlestick:ChartArea" :size="18"/></Primitive>
            <Primitive as="button" type="button" aria-label="下载图表" :disabled="!rows.length" @click="chart?.download()"
              class="grid size-9 place-items-center rounded-lg border border-solid border-subtle/30 bg-transparent text-ink hover:bg-hovered"><Camera :size="18"/></Primitive>
            <Primitive as="button" type="button" @click="expanded=!expanded" class="flex h-9 items-center gap-2 rounded-lg border border-solid border-subtle/30 bg-transparent px-3 font-sans text-sm text-ink hover:bg-hovered">
              <component :is="expanded?Minimize:Maximize" :size="16"/>{{ expanded?'退出全屏':'完整图表' }}
            </Primitive>
          </div>
        </div>
        <PriceCanvas v-if="rows.length" ref="chart" :rows="canvasRows" :visible-range="intraday?undefined:selected?.range" :symbol="symbol" :candles="candles&&ohlc" :session="intraday?minute:undefined" :baseline="selected?.before" class="h-[280px] grow md:h-[320px] min-[1800px]:h-[380px]"/>
        <div v-else-if="busy" role="status" aria-label="正在加载行情走势" class="relative flex h-[280px] grow flex-col justify-end overflow-hidden rounded-xl px-4 pt-6 pb-8 md:h-[320px] min-[1800px]:h-[380px]">
          <div class="firet-loading-bar absolute inset-x-0 top-0" aria-hidden="true" />
          <div class="grid h-[72%] grid-cols-12 items-end gap-3 md:gap-5" aria-hidden="true">
            <span v-for="(h, i) in [34, 48, 42, 60, 52, 68, 56, 74, 64, 70, 58, 78]" :key="i" class="firet-skel w-full rounded-t-md opacity-70" :style="{ height: `${h}%` }" />
          </div>
        </div>
        <div v-else role="status" class="relative grid h-[280px] grow place-content-center justify-items-center md:h-[320px] min-[1800px]:h-[380px]">
          <SessionAxis v-if="intraday" :hong-kong="symbol.startsWith('HKEX:')"/>
          {{ error||(intraday?'等待分时行情发布':'暂无历史日线') }}
          <Primitive as="button" class="border-0 bg-transparent p-3 text-focus" @click="load()">重试</Primitive>
        </div>
        <div class="mt-7 flex gap-2 overflow-x-auto pb-2 [scrollbar-width:none]" role="group" aria-label="图表时间范围">
          <Primitive v-for="w in windows" :key="w.title" as="button" type="button" :aria-pressed="period===w.title" @click="choose(w.title)"
            class="flex min-w-20 flex-1 flex-col items-center gap-1 rounded-xl border-0 bg-transparent px-2 py-3 font-sans text-base font-medium whitespace-nowrap text-subtle hover:bg-hovered aria-pressed:bg-hovered aria-pressed:text-ink">
            {{ w.title }}<span class="text-sm" :class="!w.pct?'text-subtle':w.pct>0?'text-fall':'text-rise'">{{ w.pct==null?'—':(w.pct>0?'+':'')+stockNumber(w.pct)+'%' }}</span>
          </Primitive>
        </div>
        <div class="flex flex-wrap justify-between gap-2 pt-2 text-xs">
          <span>{{ intraday?(sampleRange?'采样报价':'1分钟'):'日线' }} · {{ String(rows.at(-1)?.time ?? '—').slice(0,19).replace('T',' ') }}</span>
          <a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer">TradingView Lightweight Charts™ · Copyright © 2025 TradingView, Inc.</a>
        </div>
      </component>
    </Teleport>
  </DialogRoot>
</template>
