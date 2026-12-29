<script setup lang="ts">
import { ref, watch } from 'vue'
import { AreaSeries, ColorType, createChart, createSeriesMarkers, type UTCTimestamp } from 'lightweight-charts'
import type { PreviewPoint } from './api'

const props = defineProps<{ points: PreviewPoint[]; change: number | null }>()
const host = ref<HTMLElement>()

// 只有悬停层挂载时才创建迷你图。保留采集时点，缺少的交易分钟不插值。
watch(host, (element, _, cleanup) => {
  if (!element) return
  const chart = createChart(element, {
    autoSize: true, handleScroll: false, handleScale: false,
    layout: { background: { type: ColorType.Solid, color: 'transparent' }, attributionLogo: false },
    rightPriceScale: { visible: false, scaleMargins: { top: 0.15, bottom: 0.13 } },
    timeScale: { visible: false, timeVisible: true, minBarSpacing: 0.1 },
    grid: { vertLines: { visible: false }, horzLines: { visible: false } },
  })
  const series = chart.addSeries(AreaSeries, { lineWidth: 2, priceLineVisible: false, lastValueVisible: false })
  const markers = createSeriesMarkers(series, [], { autoScale: false })
  const stop = watch(() => [props.points, props.change], () => {
    const color = getComputedStyle(element).getPropertyValue((props.change ?? 0) < 0 ? '--region-fall' : '--region-rise').trim()
    const data = props.points.map(point => ({ time: Date.parse(point.time) / 1000 as UTCTimestamp, value: point.value }))
    series.applyOptions({ lineColor: color, topColor: color + '50', bottomColor: color + '00' })
    series.setData(data)
    const last = data.at(-1)
    if (last) markers.setMarkers([{ time: last.time, position: 'inBar', shape: 'circle', color, size: 0.5 }])
    chart.timeScale().fitContent()
  }, { immediate: true })
  cleanup(() => { stop(); chart.remove() })
}, { flush: 'post' })
</script>
<template>
  <div ref="host" class="pointer-events-none mt-1 h-20 w-full" role="img" aria-label="已发布的日内走势"/>
</template>
