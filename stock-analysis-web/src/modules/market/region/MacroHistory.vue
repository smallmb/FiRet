<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ColorType, createChart, CrosshairMode, LineSeries, LineType, type Time, type UTCTimestamp } from 'lightweight-charts'
import { number, type MacroSeries } from '../site/market-site-api'
import { historyPoints } from './macro-model'

const props = defineProps<{ row: MacroSeries; years: number; step: boolean }>()
const points = computed(() => historyPoints(props.row, props.years))
const host = ref<HTMLElement>()
const cursor = ref('')
const day = (time: Time) => new Date(Number(time) * 1000).toISOString().slice(0,10)

// 图表随容器挂载，切换指标、时间范围和主题时复用同一个画布。
watch(host, (element, _, cleanup) => {
  if (!element) return
  const chart = createChart(element, {
    autoSize: true, handleScale: false, handleScroll: false,
    layout: { background: { type: ColorType.Solid, color: 'transparent' }, attributionLogo: false, fontFamily: getComputedStyle(element).fontFamily },
    grid: { vertLines: { visible: false }, horzLines: { visible: false } },
    crosshair: { mode: CrosshairMode.Magnet, horzLine: { visible: false, labelVisible: false } },
    rightPriceScale: { borderVisible: false, entireTextOnly: true },
    timeScale: {
      borderVisible: false, minBarSpacing: 0.05, rightOffsetPixels: 16,
      tickMarkFormatter: (time: Time) => props.row.frequency === 'year' ? day(time).slice(0,4) + '年' : day(time).slice(0,7),
    },
    localization: { locale: 'zh-CN', timeFormatter: day },
  })
  const series = chart.addSeries(LineSeries, { priceLineVisible: false, crosshairMarkerRadius: 7 })
  function theme() {
    const style = getComputedStyle(element!)
    chart.applyOptions({ layout: { textColor: style.color } })
    series.applyOptions({ color: style.getPropertyValue('--region-fall').trim() })
  }
  theme()
  const observer = new MutationObserver(theme)
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
  const stop = watch([points, () => props.step], () => {
    cursor.value = ''
    const sparse = points.value.length < 21
    series.applyOptions({
      lineType: props.step ? LineType.WithSteps : LineType.Simple,
      pointMarkersVisible: sparse, pointMarkersRadius: 8, lineWidth: sparse ? 3 : 2,
      priceFormat: { type: 'custom', minMove: 0.01, formatter: (value: number) => number(value) + ' ' + props.row.unit },
    })
    series.setData(points.value.map(p => ({ time: Date.parse(p.period_end) / 1000 as UTCTimestamp, value: p.value })))
    chart.timeScale().fitContent()
  }, { immediate: true })
  chart.subscribeCrosshairMove(event => {
    const point = event.seriesData.get(series)
    cursor.value = point && 'value' in point ? day(point.time) + ' · ' + number(point.value) + ' ' + props.row.unit : ''
  })
  // 自适应尺寸变化后重新铺满选定时间段。
  const resize = new ResizeObserver(() => chart.timeScale().fitContent())
  resize.observe(element)
  cleanup(() => { resize.disconnect(); observer.disconnect(); stop(); chart.remove() })
}, { flush: 'post' })
</script>
<template>
  <div class="relative min-h-48 text-subtle">
    <div ref="host" class="absolute inset-0" role="img" :aria-label="row.name + '历史图表'"/>
    <div v-if="!points.length" role="status" class="absolute inset-0 grid place-items-center">暂无历史数据</div>
    <div v-if="cursor" class="pointer-events-none absolute top-1 left-1 z-10 rounded-lg bg-hint px-3 py-2 text-sm text-ink">{{ cursor }}</div>
  </div>
</template>
