<script setup lang="ts">

import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ArrowUpRight, Camera, Check, ChevronDown, Maximize2 } from '@lucide/vue'
import { SelectContent, SelectItem, SelectItemIndicator, SelectItemText, SelectPortal, SelectRoot, SelectTrigger, SelectViewport, TabsList, TabsRoot, TabsTrigger } from 'reka-ui'
import { AreaSeries, CandlestickSeries, ColorType, createChart, type IChartApi, type ISeriesApi, type Time, type UTCTimestamp } from 'lightweight-charts'
import { getPageBars } from './stock-page-api'
import { buildTradingSessionWhitespace, toChartTime } from '../market/chart-time'
import { animateChartReveal, animateLogicalRange, cancelRangeAnimation } from '../charts/chart-transition'
import { stockNumber } from './stock-page-model'
import type { StockBar, StockBarsResult } from './types'
const props = defineProps<{ symbol: string; currency: string }>()
const ranges = [['1天',1],['5天',5],['1月',22],['3月',66],['6月',132],['今年',0],['1年',252],['5年',1260],['全部',Infinity]] as const
const selected = ref('1天'), adjust = ref('none'), busy = ref(true), error = ref(''), bars = ref<StockBar[]>([]), host = ref<HTMLElement>(), metadata = ref<StockBarsResult>()
const style=ref('area')
const styleOptions = [{ value: 'area', label: '面积图' }, { value: 'candles', label: 'K线' }] as const
const adjustOptions = [{ value: 'none', label: '不复权' }, { value: 'qfq', label: '前复权' }, { value: 'hfq', label: '后复权' }] as const
const styleLabel = computed(() => styleOptions.find(opt => opt.value === style.value)?.label ?? '面积图')
const adjustLabel = computed(() => adjustOptions.find(opt => opt.value === adjust.value)?.label ?? '不复权')
const ohlc=computed(()=>metadata.value?.ohlc_available!==false && bars.value.length>0 && bars.value.every(row=>row.open!=null && Number.isFinite(row.open)))
const empty = computed(() => !busy.value && !bars.value.length)
let chart: IChartApi | undefined, series: ISeriesApi<'Area'> | undefined, candles: ISeriesApi<'Candlestick'> | undefined, resize: ResizeObserver | undefined, theme: MutationObserver | undefined, controller: AbortController | undefined, revision = 0, poll: ReturnType<typeof setInterval> | undefined
let loadedSymbol = ''
let renderedSeriesKey = ''
let renderedDailyCount = 0
const dailyCache = new Map<string, StockBarsResult>()
function colors() {
  const css = getComputedStyle(document.documentElement)
  const up = css.getPropertyValue('--color-up').trim() || '#f23645'
  const down = css.getPropertyValue('--color-down').trim() || '#089981'
  chart?.applyOptions({ layout: { background: { type: ColorType.Solid, color: css.getPropertyValue('--color-bg-primary').trim() || '#000' }, textColor: css.getPropertyValue('--color-text-secondary').trim() || '#787b86' }, grid: { vertLines: { visible: false }, horzLines: { color: '#787b8620' } } })
  candles?.applyOptions({ upColor: up, downColor: down, wickUpColor: up, wickDownColor: down })
}
function dailyRangeIndices(allRows: StockBar[]): { from: number; to: number } {
  const total = allRows.length
  if (!total) return { from: 0, to: 0 }
  const range = ranges.find(([name]) => name === selected.value)?.[1] ?? Infinity
  if (range === 0) {
    const year = new Date().getFullYear()
    const idx = allRows.findIndex(row => {
      const time = toChartTime(row.time)
      return new Date(typeof time === 'number' ? time * 1000 : time).getUTCFullYear() === year
    })
    return { from: idx < 0 ? 0 : idx, to: total - 1 }
  }
  return { from: Number.isFinite(range) ? Math.max(0, total - range) : 0, to: total - 1 }
}
function draw(animateRange = false) {
  if (!chart || !series) return
  const minute = selected.value === '1天'
  const seriesKey = `${props.symbol}|${adjust.value}|${minute ? '1m' : '1D'}|${style.value}|${bars.value.length}|${bars.value[0]?.time ?? ''}|${bars.value.at(-1)?.time ?? ''}`
  if (!minute && seriesKey === renderedSeriesKey && renderedDailyCount > 0) {
    // 同一日线数据内切换时间范围（5天/1月/3月/1年/全部）：平滑缩放逻辑区间，无需重置数据。
    const target = dailyRangeIndices(bars.value)
    if (animateRange) animateLogicalRange(chart, target, { duration: 480 })
    else {
      cancelRangeAnimation(chart)
      chart.timeScale().setVisibleLogicalRange(target)
    }
    return
  }
  const hadPrevious = renderedSeriesKey !== ''
  renderedSeriesKey = seriesKey
  const timeline = new Map<number, { time: Time; value?: number }>()
  // 同一时点去重后按时间排序，沿用后端的交易日留白，不填造不存在的价格。
  for (const row of bars.value) { const normalized = toChartTime(row.time); const time = typeof normalized === 'number' ? normalized : Date.parse(normalized) / 1000; if (!Number.isFinite(time) || !Number.isFinite(row.close)) continue; timeline.set(time, { time: time as UTCTimestamp, value: row.close }) }
  if (minute) for (const row of buildTradingSessionWhitespace(bars.value, metadata.value?.whitespace || [], metadata.value?.session_date, props.symbol.startsWith('HKEX:') ? 'HK' : 'CN', metadata.value?.active_session)) { const normalized = toChartTime(row.time); const time = typeof normalized === 'number' ? normalized : Date.parse(normalized) / 1000; if (Number.isFinite(time) && !timeline.has(time)) timeline.set(time, { time: time as UTCTimestamp }) }
  const sortedLine = [...timeline].sort(([a],[b]) => a-b).map(([,row]) => row)
  if(candles && style.value==='candles' && ohlc.value){const sorted=new Map<number,{time:UTCTimestamp;open:number;high:number;low:number;close:number}>();for(const row of bars.value){const time=toChartTime(row.time),stamp=typeof time==='number'?time:Date.parse(time)/1000;if(Number.isFinite(stamp)&&row.open!=null)sorted.set(stamp,{time:stamp as UTCTimestamp,open:row.open,high:row.high,low:row.low,close:row.close})}candles.setData([...sorted].sort(([a],[b])=>a-b).map(([,row])=>row));candles.applyOptions({visible:true});series.applyOptions({visible:false})}else{candles?.applyOptions({visible:false});series.applyOptions({visible:true})}
  series.setData(sortedLine)
  renderedDailyCount = minute ? 0 : sortedLine.length
  chart.applyOptions({ timeScale: { timeVisible: minute }, localization: { timeFormatter: (time: number) => new Intl.DateTimeFormat('zh-CN', { timeZone:'Asia/Shanghai', year:'numeric', month:'2-digit', day:'2-digit', ...(minute ? { hour:'2-digit' as const, minute:'2-digit' as const } : {}) }).format(new Date(time * 1000)) } })
  cancelRangeAnimation(chart)
  if (!minute && sortedLine.length) {
    chart.timeScale().setVisibleLogicalRange(dailyRangeIndices(bars.value))
  } else {
    chart.timeScale().fitContent()
  }
  if (hadPrevious && sortedLine.length) animateChartReveal(host.value)
}
async function load(refresh = false) {
  const id = ++revision; controller?.abort(); const current = controller = new AbortController(); error.value = ''
  const isDaily = selected.value !== '1天'
  const dailyKey = `${props.symbol}:${adjust.value}`
  if (isDaily && !refresh && dailyCache.has(dailyKey)) {
    const cached = dailyCache.get(dailyKey)!
    metadata.value = cached
    bars.value = cached.bars || []
    busy.value = false
    await nextTick(); draw(true)
    return
  }
  if (!refresh) busy.value = true
  try {
    const response = await getPageBars(props.symbol, isDaily ? '1D' : '1m', adjust.value, current.signal)
    if (id !== revision) return
    metadata.value = response.data
    if (isDaily && response.data) dailyCache.set(dailyKey, response.data)
    bars.value = response.data?.bars || []
    await nextTick(); draw(false)
  } catch (err) {
    if (id === revision && !current.signal.aborted) {
      console.warn('[StockPriceChart] Failed to load price bars:', err)
      error.value = '行情暂不可用'; if (!bars.value.length) draw(false)
    }
  }
  finally { if (id === revision) busy.value = false }
}
// 导出和全屏复用当前图表实例，切换形态不重新请求或刷新外壳。
function screenshot(){if(!chart)return;const a=document.createElement('a');a.download=`${props.symbol.replace(':','-')}.png`;a.href=chart.takeScreenshot().toDataURL('image/png');a.click()}
function fullscreen(){const target=host.value?.parentElement;if(document.fullscreenElement)void document.exitFullscreen();else void target?.requestFullscreen()}
watch(style,()=>draw(false))
function refresh() { if (!document.hidden && selected.value === '1天' && !busy.value) void load(true) }
watch([() => props.symbol, selected, adjust], () => {
  if (loadedSymbol !== props.symbol) {
    loadedSymbol = props.symbol
    renderedSeriesKey = ''
    dailyCache.clear()
    bars.value = []
    draw(false)
  }
  void load()
})
onMounted(() => {
  chart = createChart(host.value!, { autoSize: false, width: host.value!.clientWidth, height: 390, layout:{ attributionLogo: true, fontFamily:"-apple-system,BlinkMacSystemFont,'Trebuchet MS',Arial,sans-serif", fontSize:12 }, rightPriceScale:{ borderVisible:false }, timeScale:{ borderVisible:false, tickMarkFormatter:(time: number) => new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',...(selected.value === '1天' ? {hour:'2-digit' as const, minute:'2-digit' as const,hour12:false} : {month:'short' as const,day:'numeric' as const})}).format(new Date(time*1000)) } })
  series = chart.addSeries(AreaSeries, { lineColor:'#2962ff',topColor:'#2962ff35',bottomColor:'#2962ff00',lineWidth:2,priceFormat:{type:'price',precision:2,minMove:.01} })
  candles=chart.addSeries(CandlestickSeries,{upColor:'#f23645',downColor:'#089981',borderVisible:false,wickUpColor:'#f23645',wickDownColor:'#089981',visible:false}); colors()
  resize = new ResizeObserver(() => chart?.resize(host.value!.clientWidth,document.fullscreenElement===host.value?.parentElement?innerHeight:390)); resize.observe(host.value!)
  theme = new MutationObserver(colors); theme.observe(document.documentElement,{attributes:true})
  window.addEventListener('firet:preferences-change',colors)
  void load(); poll = setInterval(refresh,60_000); document.addEventListener('visibilitychange',refresh)
})
onBeforeUnmount(() => { cancelRangeAnimation(chart); revision++; controller?.abort(); if(poll) clearInterval(poll); window.removeEventListener('firet:preferences-change',colors); resize?.disconnect(); theme?.disconnect(); chart?.remove(); document.removeEventListener('visibilitychange',refresh) })
</script>
<template>
  <section class="stock-price-chart" :aria-busy="busy">
    <header>
      <h2>图表</h2>
      <span>{{ currency }}</span>
      <SelectRoot v-model="style">
        <SelectTrigger class="chart-select-trigger" aria-label="图表形态">
          <span>{{ styleLabel }}</span>
          <ChevronDown :size="14" aria-hidden="true" />
        </SelectTrigger>
        <SelectPortal>
          <SelectContent position="popper" :side-offset="6" class="firet-overview-menu">
            <SelectViewport>
              <SelectItem v-for="opt in styleOptions" :key="opt.value" :value="opt.value" :disabled="opt.value === 'candles' && !ohlc" class="firet-select-item">
                <SelectItemText>{{ opt.label }}</SelectItemText>
                <SelectItemIndicator class="firet-select-check"><Check :size="14" /></SelectItemIndicator>
              </SelectItem>
            </SelectViewport>
          </SelectContent>
        </SelectPortal>
      </SelectRoot>
      <button type="button" class="chart-tool" aria-label="保存图表图片" title="保存图表图片" @click="screenshot"><Camera :size="15" aria-hidden="true" /></button>
      <button type="button" class="chart-tool" aria-label="全屏图表" title="全屏图表" @click="fullscreen"><Maximize2 :size="15" aria-hidden="true" /></button>
      <SelectRoot v-model="adjust">
        <SelectTrigger class="chart-select-trigger" aria-label="价格复权">
          <span>{{ adjustLabel }}</span>
          <ChevronDown :size="14" aria-hidden="true" />
        </SelectTrigger>
        <SelectPortal>
          <SelectContent position="popper" :side-offset="6" class="firet-overview-menu">
            <SelectViewport>
              <SelectItem v-for="opt in adjustOptions" :key="opt.value" :value="opt.value" class="firet-select-item">
                <SelectItemText>{{ opt.label }}</SelectItemText>
                <SelectItemIndicator class="firet-select-check"><Check :size="14" /></SelectItemIndicator>
              </SelectItem>
            </SelectViewport>
          </SelectContent>
        </SelectPortal>
      </SelectRoot>
      <RouterLink class="chart-full-link" :to="`/chart/?symbol=${encodeURIComponent(symbol)}`">完整图表<ArrowUpRight :size="14" aria-hidden="true" /></RouterLink>
    </header>
    <div class="price-canvas-wrap">
      <div ref="host" class="price-canvas"/>
      <div v-if="(busy && !bars.length) || empty || error" class="price-chart-state" role="status">{{ busy ? '加载中…' : error || '暂无行情' }} <button v-if="error" @click="load()">重试</button></div>
    </div>
    <div class="price-ranges-bar">
      <TabsRoot v-model="selected">
        <TabsList class="price-ranges" aria-label="图表时间范围">
          <TabsTrigger v-for="[name] in ranges" :key="name" :value="name">{{ name }}</TabsTrigger>
        </TabsList>
      </TabsRoot>
      <span :data-cursor-hint="`${metadata?.session_date || ''} · ${adjust} · ${metadata?.timezone || 'Asia/Shanghai'}`" :aria-description="`${metadata?.session_date || ''} · ${adjust} · ${metadata?.timezone || 'Asia/Shanghai'}`" class="chart-info" tabindex="0" aria-label="图表时间与价格口径">ⓘ</span>
      <span v-if="bars.length" class="chart-last">{{ stockNumber(bars.at(-1)?.close) }}</span>
    </div>
  </section>
</template>
<style scoped>
.stock-price-chart{min-width:0}.chart-tool{display:inline-flex;align-items:center;justify-content:center;width:32px;height:32px;padding:0;border:1px solid #787b8640;border-radius:8px;background:none;color:inherit;cursor:pointer}.chart-tool:hover,.chart-select-trigger:hover,.chart-select-trigger[data-state=open]{background:var(--control-hover,#f0f0f0)}.chart-select-trigger{display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 10px;border:1px solid #787b8640;border-radius:8px;background:var(--color-bg-primary);color:inherit;font:inherit;font-size:13px;cursor:pointer}.chart-full-link{display:inline-flex;align-items:center;gap:3px;color:inherit;font-size:13.5px;font-weight:500}.chart-full-link:hover{color:#2962ff}.price-canvas-wrap:fullscreen{background:var(--color-bg-primary);border:0;border-radius:0}.price-canvas-wrap:fullscreen .price-canvas{height:100dvh}header{display:flex;gap:10px;align-items:center;margin-bottom:20px}h2{margin:0 auto 0 0;font-size:28px;line-height:36px;font-weight:600}header>span{font-size:12px;color:var(--color-text-secondary)}.price-canvas-wrap{position:relative;isolation:isolate;border:1px solid #787b8630;border-radius:12px;overflow:hidden}.price-canvas{position:relative;z-index:0;height:390px}.price-chart-state{position:absolute;z-index:2;inset:0;display:flex;align-items:center;justify-content:center;gap:12px;pointer-events:none;color:var(--color-text-secondary);font-size:14px}.price-chart-state button{pointer-events:auto}.price-ranges-bar{display:flex;align-items:center;gap:8px;margin-top:12px}.price-ranges{display:flex;gap:4px;overflow:auto;align-items:center}.price-ranges button,.price-chart-state button{border:0;border-radius:6px;background:none;color:inherit;font:inherit;font-size:14px;line-height:20px;font-weight:400;padding:6px 10px;white-space:nowrap;cursor:pointer}.price-ranges button[data-state=active]{background:color-mix(in srgb,var(--color-text-primary) 12%,var(--color-bg-primary));font-weight:600}.chart-info{margin-left:auto;color:var(--color-text-secondary);cursor:help}.chart-last{font-size:12px;font-variant-numeric:tabular-nums}button:focus-visible{outline:2px solid #2962ff;outline-offset:-2px}@media(max-width:600px){header{gap:8px;flex-wrap:wrap}h2{font-size:24px;line-height:32px}.price-ranges button{padding:6px 8px}}
</style>
