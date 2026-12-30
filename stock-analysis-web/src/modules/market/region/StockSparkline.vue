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
  function paint() {
    if (!element) return
    const style = getComputedStyle(element)
    const down = (props.change ?? 0) < 0
    const color = style.getPropertyValue(down ? '--region-fall' : '--region-rise').trim()
      || style.getPropertyValue(down ? '--color-down' : '--color-up').trim()
      || (down ? '#089981' : '#f23645')
    const data = props.points.map(point => ({ time: Date.parse(point.time) / 1000 as UTCTimestamp, value: point.value }))
    series.applyOptions({ lineColor: color, topColor: color + '50', bottomColor: color + '00' })
    series.setData(data)
    const last = data.at(-1)
    if (last) markers.setMarkers([{ time: last.time, position: 'inBar', shape: 'circle', color, size: 0.5 }])
    chart.timeScale().fitContent()
  }
  const stop = watch(() => [props.points, props.change], paint, { immediate: true })
  const observer = new MutationObserver(paint)
  observer.observe(document.documentElement, { attributes: true })
  window.addEventListener('firet:preferences-change', paint)
  cleanup(() => { window.removeEventListener('firet:preferences-change', paint); observer.disconnect(); stop(); chart.remove() })
}, { flush: 'post' })
</script>
<template>
  <div ref="host" class="pointer-events-none mt-1 h-20 w-full" role="img" aria-label="已发布的日内走势"/>
</template>
