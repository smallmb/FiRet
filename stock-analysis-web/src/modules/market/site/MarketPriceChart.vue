<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { AreaSeries, ColorType, createChart, type IChartApi, type ISeriesApi, type Time, type UTCTimestamp } from 'lightweight-charts'
import { indexQuoteRow, type IndexQuote } from '../index-quote-api'
import { toChartTime } from '../chart-time'
import { marketData } from './market-site-api'

const props = defineProps<{ quote: IndexQuote }>()
const row = computed(() => indexQuoteRow(props.quote))
const host = ref<HTMLElement>()
const status = ref('加载分时行情…')
const hovered = ref('')
const delayed = ref(false)
let chart: IChartApi | undefined
let area: ISeriesApi<'Area'> | undefined
let request: AbortController | undefined
let observer: MutationObserver | undefined
const clock = new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai', hour:'2-digit', minute:'2-digit'})
const states = { open:'开市', break:'午间休市', closed:'休市' }

// 指数与摘要共用最新发布的时间点，只画已有分时数据，横轴按交易所时间显示。
async function load() {
  request?.abort()
  request = new AbortController()
  const { signal } = request
  try {
    const data = await marketData<{ bars: {time:number|string;close:number}[]; is_delayed?:boolean }>(
      'indices/' + encodeURIComponent(props.quote.symbol) + '/bars', { period:'1天' }, signal)
    if (signal.aborted || !area || !chart) return
    const points = new Map<number,number>()
    const end = toChartTime(props.quote.as_of)
    for (const bar of data.bars) {
      const time = toChartTime(bar.time)
      if (Number.isFinite(time) && Number.isFinite(bar.close) && (!Number.isFinite(end) || time <= end)) points.set(time,bar.close)
    }
    area.setData([...points].sort(([a],[b]) => a-b).map(([time,value]) => ({ time:time as UTCTimestamp,value })))
    chart.timeScale().fitContent()
    delayed.value = !!data.is_delayed
    status.value = points.size ? '' : '暂无分时数据'
  } catch {
    if (!signal.aborted) status.value = '分时行情加载失败'
  }
}
function recolor() {
  if (!host.value) return
  const css = getComputedStyle(host.value)
  chart?.applyOptions({layout:{textColor:css.color}})
}
onMounted(() => {
  if (!host.value) return
  const format = (time: number) => clock.format(time*1000)
  chart = createChart(host.value,{
    autoSize:true, handleScale:false, handleScroll:false,
    layout:{background:{type:ColorType.Solid,color:'transparent'},fontSize:12},
    grid:{horzLines:{visible:false},vertLines:{visible:false}},
    rightPriceScale:{borderVisible:false,scaleMargins:{top:.06,bottom:.04}},
    timeScale:{borderVisible:false,timeVisible:true,secondsVisible:false,tickMarkFormatter:(time:Time)=>format(Number(time))},
    localization:{timeFormatter:(time:Time)=>format(Number(time))},
  })
  area = chart.addSeries(AreaSeries,{lineColor:'#089981',topColor:'#08998142',bottomColor:'#08998100',
    lineWidth:2,priceLineVisible:false,lastValueVisible:false})
  chart.subscribeCrosshairMove(event=>{
    const point = area && event.seriesData.get(area)
    hovered.value = event.time && point && 'value' in point ? format(Number(event.time))+'  '+point.value.toFixed(2) : ''
  })
  recolor()
  observer = new MutationObserver(recolor)
  observer.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme','class']})
  void load()
})
watch(()=>props.quote.as_of,load)
onBeforeUnmount(()=>{request?.abort(); observer?.disconnect(); chart?.remove()})
</script>
<template>
  <div class="index-heading">
    <img v-if="row.logo" :src="row.logo" alt="" width="56" height="56">
    <div>
      <div class="name">
        <RouterLink :to="row.href">{{ row.name }} <small>{{ row.ticker }}</small></RouterLink>
        <span v-if="quote.market_status" :data-cursor-hint="states[quote.market_status]" :aria-label="states[quote.market_status]" class="state" :class="quote.market_status"/>
      </div>
      <div class="price">{{ row.cells[0]?.text }}<small><sup v-if="delayed">D</sup>点</small>
        <span :class="row.cells[1]?.tone">{{ row.cells[1]?.text }}</span>
      </div>
    </div>
    <span class="hovered">{{ hovered }}</span>
  </div>
  <div ref="host" class="canvas" :aria-label="row.name+'分时图'"/>
  <div v-if="status" class="message" role="status">{{ status }} <button v-if="status.includes('失败')" @click="load">重试</button></div>
</template>
<style scoped>
.index-heading,.name,.price,.name a{display:flex;align-items:center;gap:8px}
.index-heading{padding:16px;gap:12px;font-weight:600;font-size:18px;line-height:24px}
.name small{border-radius:5px;background:var(--region-hover);padding:0 8px;font-size:12px;font-weight:500}
.name a:hover{color:var(--region-focus)}
.state{width:28px;height:28px;display:grid;place-items:center;border-radius:8px;color:var(--region-muted);background:color-mix(in srgb,currentColor 15%, transparent)}
.index-heading img{border-radius:50%}
.state.open{color:#089981}
.positive{color:var(--region-rise)}
.state::before{content:'';border-radius:50%;width:8px;height:8px;background:currentColor}
.price{align-items:baseline;font-size:28px;line-height:34px;font-variant-numeric:tabular-nums}
.price small{font-size:10px;line-height:12px;font-weight:400}
.price sup{display:block;color:var(--region-lag)}
.price span{font-size:18px}
.negative{color:var(--region-fall)}
.canvas{position:relative;z-index:0;height:calc(100% - 114px);color:var(--region-muted)}
.hovered,.message{color:var(--region-muted);font-size:14px;font-weight:400;margin-left:auto}
.message{position:absolute;z-index:2;inset:50% 0 auto;text-align:center}
</style>
