<script lang="ts">
import type { Time } from 'lightweight-charts'
import type { IndexQuote } from '../index-quote-api'

interface IndexBar {
  time: string | number | Time
  open?: number | null
  high?: number | null
  low?: number | null
  close: number
}

interface PreparedBars {
  bars: IndexBar[]
  whitespace: { time: Time }[]
  timezone: string
}

type Market = 'CN' | 'HKEX'

// 跨市场切换复用最近一次已加载的指数行情与走势缓存，回切时秒出旧快照并后台静默刷新。
const regionalQuotesCache: Partial<Record<Market, IndexQuote[]>> = {}
const sharedBarsCache = new Map<string, PreparedBars>()
</script>

<script setup lang="ts">

import { Primitive, ToggleGroupItem, ToggleGroupRoot } from 'reka-ui'
import { ChartArea, ChartCandlestick, Maximize, Minimize, ChevronRight } from '@lucide/vue'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import {
  AreaSeries,
  CandlestickSeries,
  ColorType,
  createChart,
  type IChartApi,
  type ISeriesApi,
} from 'lightweight-charts'
import { getRegionalIndices } from '../index-quote-api'
import logos from '../index-quote-logos.json'
import SessionAxis from '../SessionAxis.vue'
import FlashNumber from '../../../components/FlashNumber.vue'
import SkeletonBlock from '../../../components/ui/SkeletonBlock.vue'
import { buildTradingSessionWhitespace, mergeChartTimeline, toChartTime } from '../chart-time'
import { animateChartReveal, animateLogicalRange, cancelRangeAnimation } from '../../charts/chart-transition'
import { marketData } from './market-site-api'

interface IndexDefinition {
  symbol: string
  name: string
  code: string
  logo?: string
}

interface IndexBarsPayload {
  bars: IndexBar[]
  whitespace?: { time: string | number | Time }[]
  session_date?: string
  timezone?: string
}

interface IndexCard {
  definition: IndexDefinition
  quote?: IndexQuote
}

const props = defineProps<{ market: Market }>()

const mainlandDefinitions: IndexDefinition[] = [
  { symbol: 'SSE:000001', name: '上证综合指数', code: 'SSE', logo: '/assets/13fcd0522c0c80e1-sse-composite.svg' },
  { symbol: 'SZSE:399001', name: '深证成指', code: 'SZSE', logo: '/assets/cda96cb46922aced-szse-component-index.svg' },
  { symbol: 'SZSE:399106', name: '深证综合指数', code: 'SZSE', logo: '/assets/ede0279a1dcbec00-szse-composite-index.svg' },
  { symbol: 'SSE:000852', name: '中证1000指数', code: '1000', logo: '/assets/1c1e7e5b175f0b63-csi-1000-index-futures.svg' },
  { symbol: 'SSE:000002', name: '上证A股指数', code: 'SSE' },
  { symbol: 'SSE:000132', name: '上证100指数', code: 'SSE' },
  { symbol: 'SSE:000300', name: '沪深300指数', code: 'CSI', logo: '/assets/3924fa9a13aab368-csi-300-index-futures.svg' },
  { symbol: 'SSE:000985', name: '中证全指', code: 'CSI' },
  { symbol: 'SSE:000044', name: '上证中盘指数', code: 'SSE' },
]

// 香港卡片顺序与旧页面一致，首次加载前先展示静态卡槽占位，防止切换市场时卡片区塌陷跳动。
const hongKongDefinitions: IndexDefinition[] = [
  { symbol: 'HKEX:HSI', name: '恒生指数', code: 'HSI' },
  { symbol: 'HKEX:HSTECH', name: '恒生科技指数', code: 'HSTECH' },
  { symbol: 'HKEX:HSC50', name: '恒生中国50指数', code: 'HSC50' },
  { symbol: 'HKEX:HSCEI', name: '恒生中国企业指数', code: 'HSCEI' },
  { symbol: 'HKEX:HSCI', name: '恒生综合指数', code: 'HSCI' },
]
const hongKongPriority = hongKongDefinitions.map(item => item.symbol)
const periods = ['1天', '1个月', '3个月', '1年', '5年', '全部'] as const
const quoteRows = ref<IndexQuote[]>(regionalQuotesCache[props.market] ? [...regionalQuotesCache[props.market]!] : [])
const definitions = computed<IndexDefinition[]>(() => {
  if (props.market === 'CN') return mainlandDefinitions
  if (!quoteRows.value.length) return hongKongDefinitions
  const preferred = hongKongPriority
    .map(symbol => quoteRows.value.find(quote => quote.symbol === symbol))
    .filter((quote): quote is IndexQuote => Boolean(quote))
  const chosen = preferred.length ? preferred : quoteRows.value.slice(0, 5)
  return chosen.map(quote => ({
    symbol: quote.symbol,
    name: quote.name,
    code: quote.code,
    logo: (logos as Record<string, string>)[quote.symbol],
  }))
})
const selectedSymbol = ref(props.market === 'HKEX' ? 'HKEX:HSI' : mainlandDefinitions[0].symbol)
const period = ref<(typeof periods)[number]>('1天')
const chartStyle = ref<'area' | 'candles'>('area')
const chartBusy = ref(true)
const quoteError = ref(false)
const barsError = ref(false)
const quoteBusy = ref(!quoteRows.value.length)
// 仅跟踪整批替换，保证按钮插槽能感知行情加载和缓存切换。
const bars = shallowRef<IndexBar[]>([])
const noBars = computed(() => !bars.value.length)
const expanded = ref(false)
const chartTimezone = ref('Asia/Shanghai')
const cardsHost = ref<HTMLElement>()
const ribbonHost = ref<HTMLElement>()
const chartHost = ref<HTMLElement>()
const quoteTooltip = ref<{ text: string; left: number; top: number } | null>(null)
const canScrollPrevious = ref(false)
const canScrollNext = ref(false)
const cards = computed<IndexCard[]>(() => definitions.value.map(definition => ({
  definition,
  quote: quoteRows.value.find(quote => quote.symbol === definition.symbol),
})))
const selected = computed(() => cards.value.find(card => card.definition.symbol === selectedSymbol.value))
// 全屏时由弹性布局扣除行情栏与操作区，避免遮住底部按钮。
function chartHeight(): number {
  return chartHost.value?.clientHeight || 318
}

function selectPeriod(value: unknown): void {
  const item = periods.find(item => item === value)
  if (item) period.value = item
}

function selectStyle(value: unknown): void {
  if (value === 'area' || (value === 'candles' && hasOhlc.value)) chartStyle.value = value
}

let chart: IChartApi | undefined
let series: ISeriesApi<'Area'> | ISeriesApi<'Candlestick'> | undefined
let activeSeriesStyle: 'area' | 'candles' | undefined
let chartResize: ResizeObserver | undefined
let themeObserver: MutationObserver | undefined
let quoteTimer = 0
let barsTimer = 0
let quoteController: AbortController | undefined
let barsController: AbortController | undefined
let quoteRequestId = 0
let barsRequestId = 0
let isMounted = false
let whitespace: { time: Time }[] = []

function cacheBars(key: string, value: PreparedBars): void {
  sharedBarsCache.delete(key)
  sharedBarsCache.set(key, value)
  // 控制缓存体积，同时保留最近使用的品种和周期。
  if (sharedBarsCache.size > 32) sharedBarsCache.delete(sharedBarsCache.keys().next().value!)
}

function quotePrice(value: number | null | undefined): string {
  return value == null || !Number.isFinite(value)
    ? '—'
    : value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function quoteChange(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return '—'
  const sign = value > 0 ? '+' : value < 0 ? '−' : ''
  return `${sign}${Math.abs(value).toFixed(2)}%`
}

function quoteTone(value: number | null | undefined): string {
  return value == null ? '' : value < 0 ? 'is-negative' : value > 0 ? 'is-positive' : ''
}

function detailHref(card: IndexCard): string {
  const params = new URLSearchParams({
    view: 'index',
    index_symbol: card.definition.symbol,
    index_name: card.quote?.name || card.definition.name,
  })
  return `/symbols/${card.definition.symbol.replace(':', '-')}?${params}`
}

function quoteStatus(quote?: IndexQuote): string {
  if (quote?.market_status === 'open') return '开市'
  if (quote?.market_status === 'break') return '午间休市'
  if (quote?.market_status === 'closed') return '休市'
  return ''
}

function quoteDelay(quote?: IndexQuote): string {
  const age = quote?.quote_age_seconds
  if (typeof age !== 'number' || !Number.isFinite(age) || age < 0) return ''
  return `行情延时 ${Math.max(1, Math.ceil(age / 60))} 分钟`
}

function showQuoteTooltip(event: MouseEvent | FocusEvent, text: string): void {
  const anchor = event.currentTarget as HTMLElement | null
  const ribbon = ribbonHost.value
  if (!anchor || !ribbon || !text) return
  const anchorRect = anchor.getBoundingClientRect()
  const ribbonRect = ribbon.getBoundingClientRect()
  const left = anchorRect.left - ribbonRect.left + anchorRect.width / 2
  const top = anchorRect.top - ribbonRect.top - 7
  quoteTooltip.value = {
    text,
    left: Math.max(12, Math.min(left, ribbon.clientWidth - 12)),
    top,
  }
}

function hideQuoteTooltip(): void {
  quoteTooltip.value = null
}

function chartDate(time: Time): Date {
  if (typeof time === 'number') return new Date(time * 1000)
  if (typeof time === 'string') return new Date(time)
  return new Date(Date.UTC(time.year, time.month - 1, time.day))
}

function formatChartTime(time: Time, intraday: boolean): string {
  return new Intl.DateTimeFormat('zh-CN', intraday
    ? { timeZone: chartTimezone.value, hour: '2-digit', minute: '2-digit', hour12: false }
    : { timeZone: chartTimezone.value, year: 'numeric', month: '2-digit', day: '2-digit' }).format(chartDate(time))
}

function formatHistoryTick(time: Time, tickMarkType: number): string {
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-CA', {
    timeZone: chartTimezone.value, year: 'numeric', month: '2-digit', day: '2-digit',
  }).formatToParts(chartDate(time)).map(part => [part.type, part.value]))
  if (tickMarkType === 0) return `${parts.year}年`
  if (tickMarkType === 1) return `${Number(parts.month)}月`
  return `${Number(parts.day)}日`
}

function logoFor(card: IndexCard): string {
  return card.definition.logo || (logos as Record<string, string>)[card.definition.symbol] || ''
}

function updateArrows(): void {
  const host = cardsHost.value
  if (!host) return
  canScrollPrevious.value = host.scrollLeft > 2
  canScrollNext.value = host.scrollLeft + host.clientWidth < host.scrollWidth - 2
  hideQuoteTooltip()
}

// 键盘切换同步更新图表，只滚动横向卡片容器，不改变整页阅读位置。
function moveIndex(event: KeyboardEvent, index: number): void {
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
  const last = cards.value.length - 1
  const target = { ArrowLeft: Math.max(0, index - 1), ArrowRight: Math.min(last, index + 1),
    Home: 0, End: last }[event.key]
  if (target === undefined) return
  const host = cardsHost.value
  const card = cards.value[target]
  const element = host?.querySelectorAll<HTMLButtonElement>('.market-index-select')[target]
  if (!host || !card || !element) return
  event.preventDefault()
  selectedSymbol.value = card.definition.symbol
  element.focus({ preventScroll: true })
  const bounds = host.getBoundingClientRect()
  const button = element.getBoundingClientRect()
  if (button.left < bounds.left + 32 || button.right > bounds.right - 32) {
    host.scrollBy({ left: button.left - bounds.left + (button.width - bounds.width) / 2,
      behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
  }
}

function scrollCards(direction: -1 | 1): void {
  const host = cardsHost.value
  if (!host) return
  // 每次按完整卡片的步长滚动，避免翻页后首张卡被裁切。
  const first = host.firstElementChild
  const second = first?.nextElementSibling
  if (!first || !second) return
  const stride = second.getBoundingClientRect().left - first.getBoundingClientRect().left
  if (stride <= 0) return
  const count = Math.max(1, Math.round(host.clientWidth / stride))
  host.scrollBy({ left: direction * count * stride, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
}

function timeOrder(time: Time): number {
  if (typeof time === 'number') return time
  if (typeof time === 'string') return Date.parse(time.includes('T') ? time : `${time}T00:00:00Z`)
  return Date.UTC(time.year, time.month - 1, time.day) / 1000
}

function fitChartToTimeline(firstTime?: Time, lastTime?: Time): void {
  if (!chart) return
  const timeScale = chart.timeScale()
  if (firstTime != null && lastTime != null) {
    // 用真实时间边界锁定视口，避免索引换算或旧逻辑范围留下左侧空档。
    timeScale.setVisibleRange({ from: firstTime, to: lastTime })
    return
  }
  timeScale.fitContent()
}

function chartAppearance(): { background: string; text: string } {
  const theme = document.documentElement.dataset.theme
    || 'dark'
  return theme === 'light'
    ? { background: '#fff', text: '#131722' }
    : { background: '#000', text: '#d1d4dc' }
}

function ensureSeries(style: 'area' | 'candles', rising: boolean): void {
  if (!chart) return
  // 面积图与蜡烛图统一跟随全局红涨绿跌/绿涨红跌配色变量。
  const tokens = getComputedStyle(document.documentElement)
  const up = tokens.getPropertyValue('--color-up').trim() || tokens.getPropertyValue('--region-rise').trim() || '#f23645'
  const down = tokens.getPropertyValue('--color-down').trim() || tokens.getPropertyValue('--region-fall').trim() || '#089981'
  const color = rising ? up : down
  const nextStyle = style === 'candles' && hasOhlc.value ? 'candles' : 'area'
  if (activeSeriesStyle !== nextStyle) {
    if (series) chart.removeSeries(series)
    series = undefined
    activeSeriesStyle = nextStyle
    if (nextStyle === 'candles') {
      series = chart.addSeries(CandlestickSeries, {
        upColor: up, downColor: down,
        wickUpColor: up, wickDownColor: down, borderVisible: false, priceLineVisible: false,
      })
    } else {
      series = chart.addSeries(AreaSeries, {
        lineColor: color,
        topColor: color + '47',
        bottomColor: 'rgba(0,0,0,0)',
        lineWidth: 2,
        crosshairMarkerVisible: true,
        priceLineVisible: false,
      })
    }
  } else if (nextStyle === 'candles' && series) {
    ;(series as ISeriesApi<'Candlestick'>).applyOptions({ upColor: up, downColor: down, wickUpColor: up, wickDownColor: down })
  } else if (nextStyle === 'area' && series) {
    ;(series as ISeriesApi<'Area'>).applyOptions({
      lineColor: color,
      topColor: color + '47',
      bottomColor: 'rgba(0,0,0,0)',
    })
  }
}

const hasOhlc = computed(() => bars.value.length > 0 && bars.value.every(bar =>
  Number.isFinite(bar.open) && Number.isFinite(bar.high) && Number.isFinite(bar.low),
))

let lastPaintedKey = ''

function barEpochMs(time: Time): number {
  if (typeof time === 'number') return time > 1e11 ? time : time * 1000
  if (typeof time === 'string') return Date.parse(time.includes('T') ? time : `${time}T00:00:00Z`)
  return Date.UTC(time.year, time.month - 1, time.day)
}

function dailyWindowForPeriod(list: IndexBar[], targetPeriod: (typeof periods)[number]): { from: number; to: number } {
  const total = list.length
  if (total <= 1 || targetPeriod === '全部') return { from: 0, to: Math.max(0, total - 1) }
  const monthsMap: Record<string, number> = { '1个月': 1, '3个月': 3, '1年': 12, '5年': 60 }
  const months = monthsMap[targetPeriod]
  if (!months) return { from: 0, to: total - 1 }
  const lastMs = barEpochMs(list[total - 1]!.time as Time)
  const start = new Date(lastMs)
  const cutoffDay = start.getUTCDate()
  start.setUTCMonth(start.getUTCMonth() - months, 1)
  const endOfMonth = new Date(start)
  endOfMonth.setUTCMonth(endOfMonth.getUTCMonth() + 1, 0)
  start.setUTCDate(Math.min(cutoffDay, endOfMonth.getUTCDate()))
  const cutoffMs = start.getTime()
  const idx = list.findIndex(bar => barEpochMs(bar.time as Time) >= cutoffMs)
  const from = idx < 0 ? 0 : Math.min(idx, total - 1)
  return { from, to: total - 1 }
}

function paint(animateRange = false): void {
  if (!chart || !chartHost.value) return
  const appearance = chartAppearance()
  chart.applyOptions({
    width: chartHost.value.clientWidth || 320,
    height: chartHeight(),
    layout: { background: { type: ColorType.Solid, color: appearance.background }, textColor: appearance.text, attributionLogo: false },
    grid: { vertLines: { visible: false }, horzLines: { visible: false } },
    rightPriceScale: { borderVisible: false, minimumWidth: 68, tickMarkDensity: 6, scaleMargins: { top: 0.015, bottom: 0.015 } },
    timeScale: {
      borderVisible: false,
      fixLeftEdge: true,
      // 分时右侧是尚未成交的分钟，锁定右边缘会把末笔报价推到收盘位置。
      fixRightEdge: period.value !== '1天',
      lockVisibleTimeRangeOnResize: true,
      uniformDistribution: false,
      ignoreWhitespaceIndices: false,
      tickMarkMaxCharacterLength: 7,
      timeVisible: period.value === '1天',
      secondsVisible: false,
      rightOffset: 0,
      tickMarkFormatter: (time: Time, tickMarkType: number) => period.value === '1天'
        ? (chartDate(time).getUTCMinutes() % 5 === 0 ? formatChartTime(time, true) : '')
        : formatHistoryTick(time, tickMarkType),
    },
    crosshair: { vertLine: { color: '#787b8650', labelBackgroundColor: '#363a45' }, horzLine: { color: '#787b8650', labelBackgroundColor: '#363a45' } },
    localization: {
      locale: 'zh-CN',
      priceFormatter: (value: number) => value.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
      timeFormatter: (time: Time) => formatChartTime(time, period.value === '1天'),
    },
  })
  const isDaily = period.value !== '1天'
  const dailyWindow = isDaily ? dailyWindowForPeriod(bars.value, period.value) : null
  const change = selected.value?.quote?.change_percent
  const firstInWindow = dailyWindow ? bars.value[dailyWindow.from] : bars.value[0]
  const lastInWindow = bars.value[bars.value.length - 1]
  const rising = period.value === '1天' && change != null
    ? change >= 0
    : !firstInWindow || !lastInWindow || lastInWindow.close >= firstInWindow.close
  ensureSeries(chartStyle.value, rising)

  const paintKey = `${selectedSymbol.value}|${isDaily ? '1D' : '1m'}|${activeSeriesStyle}|${bars.value.length}|${bars.value[0]?.time ?? ''}|${lastInWindow?.time ?? ''}`
  if (isDaily && dailyWindow && paintKey === lastPaintedKey && bars.value.length > 1) {
    if (animateRange) animateLogicalRange(chart, dailyWindow, { duration: 480 })
    else {
      cancelRangeAnimation(chart)
      chart.timeScale().setVisibleLogicalRange(dailyWindow)
    }
    return
  }

  const hadPrevious = lastPaintedKey !== ''
  lastPaintedKey = paintKey
  // 一次替换有序序列，刷新时允许补回早盘和修订已发布的分钟线。
  const points = bars.value.map(bar => {
    const time = toChartTime(bar.time) as Time
    return activeSeriesStyle === 'candles'
      ? { time, open: Number(bar.open), high: Number(bar.high), low: Number(bar.low), close: bar.close }
      : { time, value: bar.close }
  })
  if (activeSeriesStyle !== 'candles') series?.applyOptions({ pointMarkersVisible: points.length === 1 })
  const timeline = mergeChartTimeline(points, whitespace)
  series?.setData(timeline)
  cancelRangeAnimation(chart)
  if (isDaily && dailyWindow && timeline.length > 1) {
    chart.timeScale().setVisibleLogicalRange(dailyWindow)
  } else {
    fitChartToTimeline(timeline[0]?.time, timeline[timeline.length - 1]?.time)
  }
  if (hadPrevious && timeline.length) animateChartReveal(chartHost.value)
}

async function loadQuotes(force = false): Promise<void> {
  if ((quoteBusy.value && !force) || !isMounted) return
  quoteBusy.value = true
  quoteController?.abort()
  quoteController = new AbortController()
  const requestId = ++quoteRequestId
  try {
    const payload = await getRegionalIndices(props.market, quoteController.signal)
    if (!isMounted || requestId !== quoteRequestId) return
    quoteError.value = false
    quoteRows.value = payload.data.indices
    regionalQuotesCache[props.market] = payload.data.indices
    await nextTick()
    updateArrows()
    if (!definitions.value.some(definition => definition.symbol === selectedSymbol.value)) {
      selectedSymbol.value = definitions.value[0]?.symbol || (props.market === 'HKEX' ? 'HKEX:HSI' : mainlandDefinitions[0].symbol)
    }
  } catch (err) {
    if (isMounted && requestId === quoteRequestId && !quoteController?.signal.aborted) {
      console.warn('[MarketChinaMajorIndices] Failed to load index quotes:', err)
      quoteError.value = true
    }
  } finally {
    if (requestId === quoteRequestId) quoteBusy.value = false
  }
}

async function loadBars(force = false, liveRefresh = false, animateRange = false): Promise<void> {
  if (!isMounted || !selectedSymbol.value) return
  barsController?.abort()
  const requestId = ++barsRequestId
  const fetchPeriod = period.value === '1天' ? '1天' : '全部'
  const key = `${selectedSymbol.value}|${fetchPeriod}`
  barsError.value = false
  const cached = sharedBarsCache.get(key)
  if (cached && !liveRefresh) {
    bars.value = cached.bars
    if (!hasOhlc.value) chartStyle.value = 'area'
    whitespace = cached.whitespace
    chartTimezone.value = cached.timezone
    paint(animateRange)
    if (!force && period.value !== '1天') {
      chartBusy.value = false
      return
    }
  }
  barsController = new AbortController()
  const symbol = selectedSymbol.value
  const requestedPeriod = period.value
  chartBusy.value = true
  try {
    const payload = await marketData<IndexBarsPayload>(
      `indices/${encodeURIComponent(symbol)}/bars`,
      { period: fetchPeriod, full_day: fetchPeriod === '1天' ? true : undefined },
      barsController.signal,
    )
    if (!isMounted || requestId !== barsRequestId || symbol !== selectedSymbol.value || requestedPeriod !== period.value) return
    bars.value = [...new Map((payload.bars || [])
      .filter(bar => Number.isFinite(bar.close))
      .map(bar => {
        const normalized = { ...bar, time: toChartTime(bar.time) as Time }
        return [String(normalized.time), normalized] as const
      })).values()].sort((left, right) => timeOrder(left.time as Time) - timeOrder(right.time as Time))
    if (chartStyle.value === 'candles' && !hasOhlc.value) chartStyle.value = 'area'
    chartTimezone.value = payload.timezone || 'Asia/Shanghai'
    // 坐标始终覆盖全天，未发布分钟只占时间位置，不补价格。
    whitespace = fetchPeriod === '1天'
      ? buildTradingSessionWhitespace(bars.value, [], payload.session_date, props.market === 'HKEX' ? 'HK' : 'CN')
      : (payload.whitespace || []).map(point => ({ time: toChartTime(point.time) as Time }))
    cacheBars(key, { bars: bars.value, whitespace, timezone: chartTimezone.value })
    paint(false)
  } catch (err) {
    if (isMounted && requestId === barsRequestId && !barsController.signal.aborted) {
      console.warn('[MarketChinaMajorIndices] Failed to load index bars:', err)
      barsError.value = true
      if ((liveRefresh || cached) && bars.value.length) return
      bars.value = []
      whitespace = []
      paint(false)
    }
  } finally {
    if (requestId === barsRequestId) chartBusy.value = false
  }
}

function syncChartSize(): void {
  if (!chart || !chartHost.value) return
  chart.resize(chartHost.value.clientWidth || 320, chartHeight())
}

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') expanded.value = false
}

watch(() => props.market, market => {
  quoteController?.abort()
  barsController?.abort()
  quoteBusy.value = !regionalQuotesCache[market]?.length
  quoteRows.value = regionalQuotesCache[market] ? [...regionalQuotesCache[market]!] : []
  selectedSymbol.value = market === 'HKEX' ? 'HKEX:HSI' : mainlandDefinitions[0].symbol
  const fetchKey = `${selectedSymbol.value}|${period.value === '1天' ? '1天' : '全部'}`
  const cached = sharedBarsCache.get(fetchKey)
  if (cached) {
    bars.value = cached.bars
    whitespace = cached.whitespace
    paint(false)
  }
  void loadQuotes(true)
})
watch(selectedSymbol, () => {
  const fetchKey = `${selectedSymbol.value}|${period.value === '1天' ? '1天' : '全部'}`
  const cached = sharedBarsCache.get(fetchKey)
  if (cached) {
    bars.value = cached.bars
    whitespace = cached.whitespace
    paint(false)
  }
  void loadBars(false, false, false)
})
watch(period, (nextPeriod, prevPeriod) => {
  const animateRange = nextPeriod !== '1天' && prevPeriod !== '1天'
  const fetchKey = `${selectedSymbol.value}|${nextPeriod === '1天' ? '1天' : '全部'}`
  const cached = sharedBarsCache.get(fetchKey)
  if (cached) {
    bars.value = cached.bars
    whitespace = cached.whitespace
    paint(animateRange)
  }
  void loadBars(false, false, animateRange)
})
watch(chartStyle, () => paint(false))
watch(() => selected.value?.quote?.change_percent, () => { if (period.value === '1天') paint(false) })
watch(expanded, async () => {
  await nextTick()
  requestAnimationFrame(() => {
    syncChartSize()
    paint(false)
  })
})

const handlePrefsChange = () => paint(false)

onMounted(async () => {
  await nextTick()
  if (!chartHost.value) return
  isMounted = true
  chart = createChart(chartHost.value, {
    autoSize: false,
    width: chartHost.value.clientWidth || 320,
    height: chartHeight(),
    handleScroll: false,
    handleScale: false,
    layout: {
      background: { type: ColorType.Solid, color: chartAppearance().background },
      textColor: chartAppearance().text,
      attributionLogo: false,
    },
  })
  chartResize = new ResizeObserver(() => {
    syncChartSize()
    updateArrows()
  })
  chartResize.observe(chartHost.value)
  if (cardsHost.value) chartResize.observe(cardsHost.value)
  themeObserver = new MutationObserver(() => paint(false))
  themeObserver.observe(document.documentElement, { attributes: true })
  window.addEventListener('firet:preferences-change', handlePrefsChange)
  cardsHost.value?.addEventListener('scroll', updateArrows, { passive: true })
  window.addEventListener('keydown', handleKeydown)
  updateArrows()
  void loadQuotes(true)
  void loadBars()
  quoteTimer = window.setInterval(() => {
    if (document.visibilityState === 'visible' && !quoteBusy.value) void loadQuotes()
  }, 15_000)
  barsTimer = window.setInterval(() => {
    if (!chartBusy.value && document.visibilityState === 'visible' && period.value === '1天') void loadBars(true, true)
  }, 60_000)
})

onBeforeUnmount(() => {
  isMounted = false
  quoteRequestId++
  barsRequestId++
  quoteController?.abort()
  barsController?.abort()
  window.clearInterval(quoteTimer)
  window.clearInterval(barsTimer)
  cancelRangeAnimation(chart)
  chartResize?.disconnect()
  themeObserver?.disconnect()
  window.removeEventListener('firet:preferences-change', handlePrefsChange)
  cardsHost.value?.removeEventListener('scroll', updateArrows)
  window.removeEventListener('keydown', handleKeydown)
  chart?.remove()
})
</script>

<template>
  <section class="market-index-panel" :class="{ 'is-expanded': expanded }" :aria-busy="chartBusy">
    <p v-if="quoteError" role="status" class="py-2 text-sm text-subtle">
      {{ quoteRows.length ? '指数行情更新失败，显示上次结果' : '指数行情加载失败' }}
      <Primitive as="button" class="text-focus" :disabled="quoteBusy" @click="loadQuotes(true)">重试</Primitive>
    </p>
    <p v-else-if="!quoteBusy && !quoteRows.length" role="status" class="py-2 text-sm text-subtle">
      暂无指数行情
    </p>
    <p v-if="barsError && !noBars" role="status" class="py-2 text-sm text-subtle">
      走势图更新失败，显示上次结果
      <Primitive as="button" class="text-focus" @click="loadBars(true)">重试</Primitive>
    </p>
    <div ref="ribbonHost" class="market-index-ribbon">
      <div ref="cardsHost" class="market-index-cards" role="list" aria-label="主要指数">
        <article
          v-for="(card, index) in cards"
          :key="card.definition.symbol"
          class="market-index-card"
          :class="{ 'is-selected': selectedSymbol === card.definition.symbol }"
          role="listitem"
        >
          <Primitive as="button"
            class="market-index-select"
            type="button"
            :aria-label="`显示${card.quote?.name || card.definition.name}图表`"
            :aria-pressed="selectedSymbol === card.definition.symbol"
            @keydown="moveIndex($event, index)"
            @click="selectedSymbol = card.definition.symbol"
          />
          <img
            v-if="logoFor(card)"
            class="market-index-logo"
            :src="logoFor(card)"
            alt=""
          >
          <span v-else class="market-index-logo market-index-symbol-icon" aria-hidden="true">{{ card.definition.code }}</span>
          <div class="market-index-quote">
            <div class="market-index-name-row">
              <a class="market-index-name" :href="detailHref(card)">{{ card.quote?.name || card.definition.name }}</a>
              <span
                v-if="quoteDelay(card.quote)"
                class="market-index-delay"
                :aria-label="quoteDelay(card.quote)"
                tabindex="0"
                @mouseenter="showQuoteTooltip($event, quoteDelay(card.quote))"
                @mouseleave="hideQuoteTooltip"
                @focus="showQuoteTooltip($event, quoteDelay(card.quote))"
                @blur="hideQuoteTooltip"
              >D</span>
              <span
                v-if="quoteStatus(card.quote)"
                class="market-index-status"
                :class="{ 'is-open': card.quote?.market_status === 'open' }"
                :aria-label="quoteStatus(card.quote)"
                tabindex="0"
                @mouseenter="showQuoteTooltip($event, quoteStatus(card.quote))"
                @mouseleave="hideQuoteTooltip"
                @focus="showQuoteTooltip($event, quoteStatus(card.quote))"
                @blur="hideQuoteTooltip"
              />
            </div>
            <div v-if="quoteBusy && !card.quote" class="market-index-value-row market-index-value-skeleton" aria-hidden="true">
              <SkeletonBlock inline width="78px" height="15px" radius="4px" />
              <SkeletonBlock inline width="52px" height="15px" radius="4px" />
            </div>
            <div v-else class="market-index-value-row">
              <span class="market-index-price">
                <FlashNumber
                  :value="card.quote?.price"
                  :text="quotePrice(card.quote?.price)"
                  :identity="card.definition.symbol"
                />
              </span>
              <span class="market-index-unit" translate="no">点</span>
              <span class="market-index-change" :class="quoteTone(card.quote?.change_percent)">
                <FlashNumber
                  :value="card.quote?.change_percent"
                  :text="quoteChange(card.quote?.change_percent)"
                  :identity="card.definition.symbol"
                  mode="tint"
                />
              </span>
            </div>
          </div>
        </article>
        <a class="market-index-see-all" :href="market === 'HKEX' ? '/markets/indices/quotes-hk/' : '/markets/indices/quotes-cn/'">查看所有指数<ChevronRight :size="20" aria-hidden="true" /></a>
      </div>
      <Primitive as="button" v-if="canScrollPrevious" class="market-index-arrow previous" type="button" aria-label="上一组指数" @click="scrollCards(-1)">
        <ChevronRight :size="22" aria-hidden="true" />
      </Primitive>
      <Primitive as="button" v-if="canScrollNext" class="market-index-arrow next" type="button" aria-label="下一组指数" @click="scrollCards(1)">
        <ChevronRight :size="22" aria-hidden="true" />
      </Primitive>
      <div
        v-if="quoteTooltip"
        class="market-index-hover-tooltip"
        role="tooltip"
        :style="{ left: `${quoteTooltip.left}px`, top: `${quoteTooltip.top}px` }"
      >{{ quoteTooltip.text }}</div>
    </div>

    <div class="market-index-plot-wrap">
      <div ref="chartHost" class="market-index-plot h-[260px] md:h-[318px]" :aria-label="`${selected?.quote?.name || selected?.definition.name || '指数'} ${period}走势`" role="img" />
      <Transition name="firet-fade">
        <div v-if="chartBusy && noBars" class="market-index-chart-skeleton" role="status" aria-label="正在加载走势图">
          <div class="market-index-chart-grid" aria-hidden="true">
            <span v-for="line in 4" :key="line" class="market-index-chart-gridline" />
          </div>
          <div class="market-index-chart-bars" aria-hidden="true">
            <span v-for="(h, i) in [32, 46, 40, 58, 52, 64, 48, 72, 62, 68, 54, 76]" :key="i" class="firet-skel market-index-chart-col" :style="{ height: `${h}%` }" />
          </div>
        </div>
      </Transition>
      <SessionAxis v-if="noBars && !chartBusy && period==='1天'" :hong-kong="market==='HKEX'"/>
      <div v-if="noBars && !chartBusy && barsError" class="market-index-empty" role="status">
        <span>走势图加载失败 <Primitive as="button" class="text-focus" @click="loadBars(true)">重试</Primitive></span>
      </div>
      <p v-else-if="noBars && !chartBusy" class="market-index-empty" role="status">{{ period==='1天' ? '暂无分时数据' : '暂无图表数据' }}</p>
    </div>

    <!-- 周期和图形都保持单选，方向键可在同组按钮之间移动。 -->
    <div class="market-index-toolbar mt-4 flex flex-wrap items-center justify-between gap-3 md:mt-[30px]">
      <ToggleGroupRoot type="single" :model-value="period" aria-label="图表周期" @update:model-value="selectPeriod"
        class="flex min-w-0 items-center gap-1 overflow-x-auto md:gap-1.5 [scrollbar-width:none]">
        <ToggleGroupItem v-for="item in periods" :key="item" :value="item"
          class="h-10 shrink-0 rounded-lg border-0 bg-transparent px-2 font-sans text-sm font-medium whitespace-nowrap text-subtle hover:bg-hovered data-[state=on]:bg-hovered data-[state=on]:text-ink md:min-w-14 md:px-4 md:text-base">
          {{ item }}
        </ToggleGroupItem>
      </ToggleGroupRoot>
      <div class="ml-auto flex items-center gap-3" role="group" aria-label="图表操作">
        <ToggleGroupRoot type="single" :model-value="chartStyle" aria-label="图表类型" @update:model-value="selectStyle"
          class="flex h-10 items-center gap-0.5 rounded-lg bg-hovered p-0.5">
          <ToggleGroupItem :data-cursor-hint="style === 'area' ? '面积图' : 'K线图'" :aria-description="style === 'area' ? '面积图' : 'K线图'" v-for="style in (['area','candles'] as const)" :key="style" :value="style"
            :disabled="style === 'candles' && !hasOhlc"
            :aria-label="style === 'area' ? '面积图' : 'K线图'"
            class="grid size-9 place-items-center rounded-md border-0 bg-transparent text-subtle hover:text-ink disabled:opacity-40 data-[state=on]:bg-subtle/30 data-[state=on]:text-ink">
            <component :is="style === 'area' ? ChartArea : ChartCandlestick" :size="21" :stroke-width="1.3" />
          </ToggleGroupItem>
        </ToggleGroupRoot>
        <Primitive :data-cursor-hint="expanded ? '退出全屏' : '完整图表'" :aria-description="expanded ? '退出全屏' : '完整图表'" as="button" type="button" :aria-pressed="expanded" :aria-label="expanded ? '退出全屏' : '完整图表'"
 @click="expanded = !expanded"
          class="grid size-10 place-items-center rounded-lg border border-solid border-subtle/30 bg-transparent text-subtle hover:bg-hovered">
          <component :is="expanded ? Minimize : Maximize" :size="18" :stroke-width="1.25" />
        </Primitive>
      </div>
    </div>

    <div class="market-index-footnote">
      <span>TradingView Lightweight Charts™ · Copyright © 2025 <a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer">TradingView, Inc.</a></span>
    </div>
  </section>
</template>
