<script setup lang="ts">

import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { AreaSeries, CandlestickSeries, ColorType, createChart, type IChartApi, type ISeriesApi, type Time, type UTCTimestamp } from 'lightweight-charts'
import { getPageBars } from './stock-page-api'
import { buildTradingSessionWhitespace, toChartTime } from '../market/chart-time'
import { stockNumber } from './stock-page-model'
import type { StockBar, StockBarsResult } from './types'
const props = defineProps<{ symbol: string; currency: string }>()
const ranges = [['1天',1],['5天',5],['1月',22],['3月',66],['6月',132],['今年',0],['1年',252],['5年',1260],['全部',Infinity]] as const
const selected = ref('1天'), adjust = ref('none'), busy = ref(true), error = ref(''), bars = ref<StockBar[]>([]), host = ref<HTMLElement>(), metadata = ref<StockBarsResult>()
const style=ref('area')
const ohlc=computed(()=>metadata.value?.ohlc_available!==false && bars.value.length>0 && bars.value.every(row=>row.open!=null && Number.isFinite(row.open)))
const empty = computed(() => !busy.value && !bars.value.length)
let chart: IChartApi | undefined, series: ISeriesApi<'Area'> | undefined, candles: ISeriesApi<'Candlestick'> | undefined, resize: ResizeObserver | undefined, theme: MutationObserver | undefined, controller: AbortController | undefined, revision = 0, poll: ReturnType<typeof setInterval> | undefined
function colors() {
  const css = getComputedStyle(document.documentElement)
  const up = css.getPropertyValue('--color-up').trim() || '#f23645'
  const down = css.getPropertyValue('--color-down').trim() || '#089981'
  chart?.applyOptions({ layout: { background: { type: ColorType.Solid, color: css.getPropertyValue('--color-bg-primary').trim() || '#000' }, textColor: css.getPropertyValue('--color-text-secondary').trim() || '#787b86' }, grid: { vertLines: { visible: false }, horzLines: { color: '#787b8620' } } })
  candles?.applyOptions({ upColor: up, downColor: down, wickUpColor: up, wickDownColor: down })
}
function draw() {
  if (!chart || !series) return
  const minute = selected.value === '1天'
  const timeline = new Map<number, { time: Time; value?: number }>()
  // 同一时点去重后按时间排序，沿用后端的交易日留白，不填造不存在的价格。
  for (const row of bars.value) { const normalized = toChartTime(row.time); const time = typeof normalized === 'number' ? normalized : Date.parse(normalized) / 1000; if (!Number.isFinite(time) || !Number.isFinite(row.close)) continue; timeline.set(time, { time: time as UTCTimestamp, value: row.close }) }
  if (minute) for (const row of buildTradingSessionWhitespace(bars.value, metadata.value?.whitespace || [], metadata.value?.session_date, props.symbol.startsWith('HKEX:') ? 'HK' : 'CN', metadata.value?.active_session)) { const normalized = toChartTime(row.time); const time = typeof normalized === 'number' ? normalized : Date.parse(normalized) / 1000; if (Number.isFinite(time) && !timeline.has(time)) timeline.set(time, { time: time as UTCTimestamp }) }
  if(candles && style.value==='candles' && ohlc.value){const sorted=new Map<number,{time:UTCTimestamp;open:number;high:number;low:number;close:number}>();for(const row of bars.value){const time=toChartTime(row.time),stamp=typeof time==='number'?time:Date.parse(time)/1000;if(Number.isFinite(stamp)&&row.open!=null)sorted.set(stamp,{time:stamp as UTCTimestamp,open:row.open,high:row.high,low:row.low,close:row.close})}candles.setData([...sorted].sort(([a],[b])=>a-b).map(([,row])=>row));candles.applyOptions({visible:true});series.applyOptions({visible:false})}else{candles?.applyOptions({visible:false});series.applyOptions({visible:true})}
  series.setData([...timeline].sort(([a],[b]) => a-b).map(([,row]) => row))
  chart.applyOptions({ timeScale: { timeVisible: minute }, localization: { timeFormatter: (time: number) => new Intl.DateTimeFormat('zh-CN', { timeZone:'Asia/Shanghai', year:'numeric', month:'2-digit', day:'2-digit', ...(minute ? { hour:'2-digit' as const, minute:'2-digit' as const } : {}) }).format(new Date(time * 1000)) } })
  chart.timeScale().fitContent()
}
async function load(refresh = false) {
  const id = ++revision; controller?.abort(); const current = controller = new AbortController(); if (!refresh) busy.value = true; error.value = ''
  try {
    const response = await getPageBars(props.symbol, selected.value === '1天' ? '1m' : '1D', adjust.value, current.signal)
    if (id !== revision) return
    metadata.value = response.data
    let rows = response.data?.bars || []
    const range = ranges.find(([name]) => name === selected.value)?.[1] ?? Infinity
    if (selected.value !== '1天') rows = range === 0 ? rows.filter(row => { const time = toChartTime(row.time); return new Date(typeof time === 'number' ? time * 1000 : time).getUTCFullYear() === new Date().getFullYear() }) : rows.slice(-range)
    bars.value = rows; await nextTick(); draw()
  } catch (err) {
    if (id === revision && !current.signal.aborted) {
      console.warn('[StockPriceChart] Failed to load price bars:', err)
      error.value = '行情暂不可用'; bars.value = []; draw()
    }
  }
  finally { if (id === revision) busy.value = false }
}
// 导出和全屏复用当前图表实例，切换形态不重新请求或刷新外壳。
function screenshot(){if(!chart)return;const a=document.createElement('a');a.download=`${props.symbol.replace(':','-')}.png`;a.href=chart.takeScreenshot().toDataURL('image/png');a.click()}
function fullscreen(){const target=host.value?.parentElement;if(document.fullscreenElement)void document.exitFullscreen();else void target?.requestFullscreen()}
watch(style,draw)
function refresh() { if (!document.hidden && selected.value === '1天' && !busy.value) void load(true) }
watch([() => props.symbol, selected, adjust], () => { bars.value = []; draw(); void load() })
onMounted(() => {
  chart = createChart(host.value!, { autoSize: false, width: host.value!.clientWidth, height: 390, layout:{ attributionLogo: true, fontFamily:"-apple-system,BlinkMacSystemFont,'Trebuchet MS',Arial,sans-serif", fontSize:12 }, rightPriceScale:{ borderVisible:false }, timeScale:{ borderVisible:false, tickMarkFormatter:(time: number) => new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',...(selected.value === '1天' ? {hour:'2-digit' as const, minute:'2-digit' as const,hour12:false} : {month:'short' as const,day:'numeric' as const})}).format(new Date(time*1000)) } })
  series = chart.addSeries(AreaSeries, { lineColor:'#2962ff',topColor:'#2962ff35',bottomColor:'#2962ff00',lineWidth:2,priceFormat:{type:'price',precision:2,minMove:.01} })
  candles=chart.addSeries(CandlestickSeries,{upColor:'#f23645',downColor:'#089981',borderVisible:false,wickUpColor:'#f23645',wickDownColor:'#089981',visible:false}); colors()
  resize = new ResizeObserver(() => chart?.resize(host.value!.clientWidth,document.fullscreenElement===host.value?.parentElement?innerHeight:390)); resize.observe(host.value!)
  theme = new MutationObserver(colors); theme.observe(document.documentElement,{attributes:true})
  window.addEventListener('firet:preferences-change',colors)
  void load(); poll = setInterval(refresh,60_000); document.addEventListener('visibilitychange',refresh)
})
onBeforeUnmount(() => { revision++; controller?.abort(); if(poll) clearInterval(poll); window.removeEventListener('firet:preferences-change',colors); resize?.disconnect(); theme?.disconnect(); chart?.remove(); document.removeEventListener('visibilitychange',refresh) })
</script>
<template>
  <section class="stock-price-chart" :aria-busy="busy"><header><h2>图表</h2><span>{{ currency }}</span><select v-model="style" aria-label="图表形态"><option value="area">面积图</option><option value="candles" :disabled="!ohlc">K线</option></select><button class="chart-tool" aria-label="保存图表图片" @click="screenshot">▣</button><button class="chart-tool" aria-label="全屏图表" @click="fullscreen">⛶</button><select v-model="adjust" aria-label="价格复权"><option value="none">不复权</option><option value="qfq">前复权</option><option value="hfq">后复权</option></select><RouterLink :to="`/chart/?symbol=${encodeURIComponent(symbol)}`">完整图表 ↗</RouterLink></header><div class="price-canvas-wrap"><div ref="host" class="price-canvas"/><div v-if="busy || empty || error" class="price-chart-state" role="status">{{ busy ? '加载中…' : error || '暂无行情' }} <button v-if="error" @click="load()">重试</button></div></div><div class="price-ranges" role="tablist" aria-label="图表时间范围"><button v-for="[name] in ranges" :key="name" role="tab" :aria-selected="selected === name" @click="selected = name">{{ name }}</button><span :data-cursor-hint="`${metadata?.session_date || ''} · ${adjust} · ${metadata?.timezone || 'Asia/Shanghai'}`" :aria-description="`${metadata?.session_date || ''} · ${adjust} · ${metadata?.timezone || 'Asia/Shanghai'}`" class="chart-info" tabindex="0" aria-label="图表时间与价格口径">ⓘ</span><span v-if="bars.length" class="chart-last">{{ stockNumber(bars.at(-1)?.close) }}</span></div></section>
</template>
<style scoped>
.stock-price-chart{min-width:0}.chart-tool{padding:6px;border:1px solid #787b8640;border-radius:6px;background:none;color:inherit;cursor:pointer}.price-canvas-wrap:fullscreen{background:var(--color-bg-primary);border:0;border-radius:0}.price-canvas-wrap:fullscreen .price-canvas{height:100dvh}header{display:flex;gap:16px;align-items:center;margin-bottom:20px}h2{margin:0 auto 0 0;font-size:28px;line-height:36px;font-weight:600}header span{font-size:12px;color:var(--color-text-secondary)}header a{color:inherit;text-decoration:none;font-size:14px}select{border:1px solid #787b8640;border-radius:6px;background:var(--color-bg-primary);color:inherit;padding:6px;font:inherit}.price-canvas-wrap{position:relative;border:1px solid #787b8630;border-radius:12px;overflow:hidden}.price-canvas{height:390px}.price-chart-state{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;gap:12px;pointer-events:none;color:var(--color-text-secondary);font-size:14px}.price-chart-state button{pointer-events:auto}.price-ranges{display:flex;gap:4px;overflow:auto;align-items:center;margin-top:12px}.price-ranges button,.price-chart-state button{border:0;border-radius:6px;background:none;color:inherit;font:inherit;font-size:14px;line-height:20px;font-weight:400;padding:6px 10px;white-space:nowrap;cursor:pointer}.price-ranges button[aria-selected=true]{background:color-mix(in srgb,var(--color-text-primary) 12%,var(--color-bg-primary));font-weight:600}.chart-info{margin-left:auto;color:var(--color-text-secondary);cursor:help}.chart-last{font-size:12px;font-variant-numeric:tabular-nums}button:focus-visible,select:focus-visible{outline:2px solid #2962ff;outline-offset:-2px}@media(max-width:600px){header{gap:8px;flex-wrap:wrap}h2{font-size:24px;line-height:32px}header a{font-size:12px}.price-ranges button{padding:6px 8px}}
</style>
