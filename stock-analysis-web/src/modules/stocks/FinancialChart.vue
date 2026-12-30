<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { Chart } from '@antv/g2'
import { stockAmount } from './stock-page-model'
const props = defineProps<{ data: { period: string; metric: string; value: number; currency?: string; unit?: string }[]; percent?: boolean; kind?: 'bars' | 'line' | 'donut' }>()
const host = ref<HTMLElement>(), failed = ref(false)
let chart: Chart | undefined, theme: MutationObserver | undefined, visibility: IntersectionObserver | undefined, disposed = false, drawing = false, queued = false, visible = false
// 图表进入可视区域后才加载和绘制；串行更新，避免切主题时并发销毁正在渲染的画布。
async function draw() {
  if (disposed || !visible) return
  if (drawing) { queued = true; return }
  drawing = true; failed.value = false
  try {
    if (!props.data.length || !host.value) { chart?.destroy(); chart = undefined; return }
    const { Chart } = await import('@antv/g2'); if (disposed) return
    chart?.destroy()
    const css = getComputedStyle(document.documentElement), text = css.getPropertyValue('--color-text-primary').trim()
    const instance = new Chart({ container:host.value, autoFit:true, height:260 }); chart = instance
    const donut = props.kind === 'donut'
    const currencies = [...new Set(props.data.flatMap(row => row.currency ? [row.currency + (row.unit === 'currency_per_share' ? '/股' : '')] : []))]
    const unit = currencies.length === 1 ? ' ' + currencies[0] : ''
    instance.options({ type:props.kind === 'line' ? 'line':'interval', data:props.data, encode:donut ? {y:'value',color:'metric'}:{x:'period',y:'value',color:'metric'}, transform:donut ? [{type:'stackY'}]:props.kind === 'line' ? []:[{type:'dodgeX'}], ...(donut ? {coordinate:{type:'theta',innerRadius:.78}}:{}), scale:{color:{range:['#5b9cf6','#ffab40','#089981','#b35cff']}}, theme:{type:document.documentElement.dataset.theme === 'dark' ? 'dark':'light',view:{viewFill:'transparent',plotFill:'transparent'}}, axis:donut ? false:{x:{title:false,labelFill:text,labelFillOpacity:1,labelFontSize:12},y:{title:false,labelFill:text,labelFillOpacity:1,labelFontSize:12,labelFormatter:(value:number)=>props.percent ? `${value}%`:stockAmount(value) + unit,gridStroke:'#787b8620'}}, legend:{color:{title:false}}, tooltip:true })
    await instance.render()
  } catch (err) {
    if (!disposed) {
      console.warn('[FinancialChart] Failed to render chart:', err)
      failed.value = true
    }
  }
  finally { drawing = false; if (queued && !disposed) { queued = false; void draw() } }
}
watch(() => [props.data,props.percent,props.kind],draw)
onMounted(() => { visibility = new IntersectionObserver(entries => { visible = entries.some(entry => entry.isIntersecting); if (visible) void draw() }, { rootMargin:'400px' }); if (host.value) visibility.observe(host.value); theme = new MutationObserver(draw); theme.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']}) })
onBeforeUnmount(() => { disposed = true; visibility?.disconnect(); theme?.disconnect(); chart?.destroy() })
</script>
<template><div class="financial-chart overflow-hidden" :aria-label="data.map(row => `${row.period} ${row.metric} ${row.value}`).join('；')"><div v-show="data.length" ref="host" class="financial-canvas"/><p v-if="!data.length" class="financial-empty">暂无数据</p><p v-if="failed" role="alert" class="financial-empty">图表暂不可用</p></div></template>
<style scoped>.financial-chart{min-width:0;min-height:260px}.financial-canvas{height:260px}.financial-empty{display:grid;place-items:center;min-height:240px;margin:0;font-size:14px;color:var(--color-text-secondary)}</style>
