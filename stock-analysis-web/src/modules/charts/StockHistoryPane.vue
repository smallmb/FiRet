<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { AreaSeries, CandlestickSeries, ColorType, HistogramSeries, LineSeries, createChart, createSeriesMarkers, type Time, type MouseEventParams } from 'lightweight-charts'
import { number } from '../market/site/market-site-api'
import { animateLogicalRange, cancelRangeAnimation } from './chart-transition'
import { rangeStart, type DailyBar } from './market-chart-data'

const props = defineProps<{ bars: DailyBar[]; markers: [string, number][]; line: boolean; average: boolean; range: number }>()
const emit = defineEmits<{ filter: [day: string] }>()
const host = ref<HTMLElement>()
const hover = ref<DailyBar>()
const bar = computed(() => hover.value ?? props.bars.at(-1))
const count = computed(() => props.markers.find(([time]) => time === bar.value?.time)?.[1])
const date = (time: Time) => typeof time === 'object'
  ? [time.year, String(time.month).padStart(2,'0'), String(time.day).padStart(2,'0')].join('-') : String(time)

// 图表只持有真实日线。量柱与价格共用时间轴，均线从第 20 根有效日线开始。
watch(host, (element, _, cleanup) => {
  if (!element) return
  const chart = createChart(element, {
    autoSize: true, localization: { locale: 'zh-CN' },
    layout: { background: { type:ColorType.Solid, color:'transparent' }, fontFamily:getComputedStyle(element).fontFamily },
    timeScale: { rightOffset: 4, minBarSpacing: 0.03, borderVisible: false },
    rightPriceScale: { borderVisible:false, scaleMargins:{top:0.13,bottom:0.25}, entireTextOnly:true },
  })
  const candle = chart.addSeries(CandlestickSeries, { borderVisible:false })
  const line = chart.addSeries(AreaSeries, { lineWidth:2 })
  const volume = chart.addSeries(HistogramSeries, { priceScaleId:'volume', priceFormat:{type:'volume'}, priceLineVisible:false, lastValueVisible:false })
  volume.priceScale().applyOptions({ scaleMargins:{ top:0.85, bottom:0 } })
  const average = chart.addSeries(LineSeries, { lineWidth:2, priceLineVisible:false, lastValueVisible:false })
  const stamps = createSeriesMarkers(candle, [])
  const curveStamps = createSeriesMarkers(line, [])
  const lookup = new Map(props.bars.map(bar => [bar.time,bar]))
  candle.setData(props.bars)
  line.setData(props.bars.map(bar => ({time:bar.time,value:bar.close})))
  let sum = 0
  average.setData(props.bars.flatMap((bar,index) => {
    sum += bar.close - (props.bars[index-20]?.close ?? 0)
    return index < 19 ? [] : [{ time:bar.time, value:sum/20 }]
  }))
  const theme = ref(0)
  const observer = new MutationObserver(() => theme.value++)
  observer.observe(document.documentElement,{ attributes:true, attributeFilter:['data-theme'] })
  const stopTheme = watch(theme, () => {
    const style = getComputedStyle(element)
    const token = (key:string) => style.getPropertyValue('--' + key).trim()
    const up = token('stock-rise'), down = token('stock-fall'), focus = token('region-focus')
    const grid = {color:token('region-muted') + '20'}
    chart.applyOptions({layout:{textColor:style.color},grid:{vertLines:grid,horzLines:grid}})
    candle.applyOptions({upColor:up, downColor:down, wickUpColor:up, wickDownColor:down})
    line.applyOptions({lineColor:focus, topColor:focus+'50', bottomColor:focus+'00'})
    average.applyOptions({color:token('region-lag')})
    volume.setData(props.bars.filter(b => Number.isFinite(b.volume)).map(b => ({
      time:b.time, value:b.volume, color:(b.close >= b.open ? up : down) + '80',
    })))
  }, {immediate:true})
  const stopView = watch(() => [props.markers, props.line, props.average, theme.value], () => {
    candle.applyOptions({visible:!props.line})
    line.applyOptions({visible:props.line})
    average.applyOptions({visible:props.average})
    const color = getComputedStyle(element).getPropertyValue('--region-focus').trim()
    const markers = props.markers.map(([time]) => ({
      time, position:'belowBar' as const, shape:'circle' as const, color, size:0.7, id:time,
    }))
    stamps.setMarkers(props.line ? [] : markers)
    curveStamps.setMarkers(props.line ? markers : [])
  }, { immediate:true })
  let initializedRange = false
  const stopRange = watch(() => props.range, range => {
    const target = !range
      ? { from: 0, to: Math.max(0, props.bars.length - 1) }
      : { from: rangeStart(props.bars, range), to: props.bars.length + 3 }
    if (!initializedRange) {
      initializedRange = true
      if (!range) chart.timeScale().fitContent()
      else chart.timeScale().setVisibleLogicalRange(target)
    } else {
      animateLogicalRange(chart, target, { duration: 460 })
    }
  }, { immediate:true })
  chart.subscribeCrosshairMove(event => { hover.value = event.time ? lookup.get(date(event.time)) : undefined })
  chart.subscribeClick((event: MouseEventParams) => {
    const day = event.time && date(event.time)
    if (day && props.markers.some(([key]) => day === key)) emit('filter', day)
  })
  cleanup(() => { cancelRangeAnimation(chart); stopRange(); stopView(); stopTheme(); observer.disconnect(); chart.remove() })
}, { flush:'post' })
</script>
<template>
  <div class="relative h-[55dvh] min-h-80 flex-1">
    <div ref="host" class="absolute inset-0 text-subtle" role="img" aria-label="日线行情、成交量及新闻标记"/>
    <div v-if="bar"
      class="pointer-events-none absolute top-2 right-16 left-3 z-10 flex flex-wrap gap-x-3 text-xs leading-4 md:text-sm">
      <span>{{ bar.time }}</span>
      <span :class="bar.close >= bar.open ? 'text-fall' : 'text-rise'">
        开 {{ number(bar.open) }}　高 {{ number(bar.high) }}　低 {{ number(bar.low) }}　收 {{ number(bar.close) }}
      </span>
      <span>量 {{ number(bar.volume) }}</span>
      <span v-if="count" class="text-focus">{{ count }} 篇新闻</span>
    </div>
  </div>
</template>
