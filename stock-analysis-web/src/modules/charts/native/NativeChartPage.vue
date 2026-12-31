<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Search, ChartCandlestick, ChartLine, ChartNoAxesCombined, BellPlus, Rewind,
  Maximize, Camera, Crosshair, MoveUpRight, Minus, ListTree, Brush,
  Trash2, Lock, LockOpen, Eye, EyeOff, House, CircleHelp, List, Newspaper, CalendarDays,
  ChevronUp, ChevronRight, X, Star, Plus, ArrowUpRight, Sparkles } from '@lucide/vue'
import { searchStocks } from '../../stocks/searchStocks'
import { DialogClose, DialogContent, DialogOverlay, DialogPortal, DialogRoot, DialogTitle, Primitive } from 'reka-ui'
import { securityChart } from './security-chart'
import { paintChart, type Candle, type Drawing, type Metrics } from './chart-painter'
import { buildCandles, type WorkSymbol } from './chart-model'
import type { ChartCopilotContext } from './chart-copilot'
import { activeChartContext, copilotOpen, copilotOverlay, copilotFloatingStyle, toggleCopilot } from '../../copilot/copilot-state'
// 首次请求前不展示任何占位行情。
const emptySymbol: WorkSymbol = { ticker:'', exchange:'', name:'', price:NaN, change:NaN, color:'' }
const route=useRoute(),router=useRouter(),canvas=ref<HTMLCanvasElement>(),searchOpen=ref(false),noticeOpen=ref(false),searchInput=ref<HTMLInputElement>()
const symbols=ref<WorkSymbol[]>([]),selected=ref<WorkSymbol>(emptySymbol),timeframe=ref('1D'),visible=ref(160),offset=ref(0),chartType=ref('candles'),sma=ref(false),tool=ref('cursor'),locked=ref(false),hidden=ref(false),drawings=ref<Drawing[]>([]),draft=ref<Drawing|null>(null),cursor=ref<{x:number;y:number}|null>(null),hover=ref<Candle>(),candles=ref<Candle[]>([]),watchOpen=ref(true),panel=ref(''),search=ref(''),noticeTitle=ref(''),noticeBody=ref(''),busy=ref(false),error=ref(''),replaying=ref(false),clock=ref(''),dark=ref(true),favorites=ref<string[]>([]),download=ref<HTMLAnchorElement>(),downloadHref=ref('')
const intervals=[['1h','一小时'],['4h','四小时'],['1D','日线'],['1W','周线'],['1M','月线']],ranges=[['一月',30],['三月',65],['六月',130],['今年以来',180],['一年',240],['全部',400]] as const
// 侧栏只配置业务动作，线条和图形由 Lucide 提供。
const tools = [['cursor',Crosshair,'十字光标'],['line',MoveUpRight,'趋势线'],
  ['horizontal',Minus,'水平线'],['fib',ListTree,'斐波那契回撤'],['brush',Brush,'画笔']] as const
const intervalLabel=computed(()=>intervals.find(t=>t[0]===timeframe.value)?.[1])
// 助手分栏与自选列表互斥，关闭后恢复打开前的自选状态。
let previousWatchOpen=true
watch(copilotOpen,open=>{
 if(open){previousWatchOpen=watchOpen.value;watchOpen.value=false}
 else watchOpen.value=previousWatchOpen
},{immediate:true,flush:'sync'})
function toggleWatchlist(){
 if(copilotOpen.value){copilotOpen.value=false;watchOpen.value=true;return}
 watchOpen.value=!watchOpen.value
}
const copilotContext=computed<ChartCopilotContext>(()=>{
 return {symbol:`${selected.value.exchange}:${selected.value.ticker}`,name:selected.value.name,
   timeframe:timeframe.value,currency:selected.value.snapshot?.currency||'',sma20:sma.value}
})
// 页头打开助手时使用图表分栏和实时更新的图表上下文。
watch(copilotContext,context=>{activeChartContext.value=context},{immediate:true,flush:'sync'})
type Match = Pick<WorkSymbol,'exchange'|'ticker'|'name'>
const remote = ref<Match[]>([])
const searching = ref(false)
const failed = ref(false)
const results = computed(() => {
  const term = search.value.trim().toLowerCase()
  const loaded = symbols.value.filter(s => `${s.exchange}:${s.ticker} ${s.name}`.toLowerCase().includes(term))
  const entries = [...loaded, ...remote.value].map(s => [s.exchange + ':' + s.ticker, s] as const)
  return [...new Map(entries).values()]
})
// 输入变化或离开页面时取消旧搜索，避免迟到的结果覆盖新查询。
watch(search, (text, _, cleanup) => {
  const term = text.trim()
  remote.value = []
  failed.value = false
  searching.value = Boolean(term)
  if (!term) return
  const abort = new AbortController()
  const timer = setTimeout(async () => {
    const responses = await searchStocks(term, abort.signal)
    if (abort.signal.aborted) return
    remote.value = responses.flatMap(r => r.status === 'fulfilled' ? r.value.map(stock => ({
      exchange: stock.symbol.split(':')[0]!, ticker: stock.code, name: stock.name,
    })) : [])
    failed.value = responses.every(r => r.status === 'rejected')
    searching.value = false
  }, 250)
  cleanup(() => {clearTimeout(timer); abort.abort()})
})
const quote=computed(()=>selected.value.snapshot?.quote),fundamentals=computed(()=>selected.value.snapshot?.fundamentals||{})
const detailsPath=computed(()=>`/symbols/${selected.value.exchange?selected.value.exchange+'-':''}${selected.value.ticker}`)
const panelText:Record<string,string>={watch:'可从右侧自选列表切换品种。',pine:'当前版本未接入脚本编译服务。',strategy:'当前版本未接入策略执行引擎。',trading:'未连接经纪商或交易账户。'}
let metrics:Metrics|null=null,resize:ResizeObserver|undefined,theme:MutationObserver|undefined,frame=0,controller:AbortController|undefined,revision=0,clockTimer:ReturnType<typeof setInterval>|undefined,replayTimer:ReturnType<typeof setInterval>|undefined,drag:{x:number;offset:number}|null=null
function number(value:unknown){return value!=null&&value!==''&&Number.isFinite(Number(value))?Number(value).toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2}):'—'}
function amount(value:unknown){return value!=null&&Number.isFinite(Number(value))?Number(value)>=1e8?(Number(value)/1e8).toFixed(2)+'亿':Number(value).toLocaleString('zh-CN'):'—'}
function schedule(){if(!frame)frame=requestAnimationFrame(()=>{frame=0;if(canvas.value)metrics=paintChart(canvas.value,{candles:candles.value,visible:visible.value,offset:offset.value,type:chartType.value,sma:sma.value,dark:dark.value,hidden:hidden.value,drawings:drawings.value,draft:draft.value,cursor:cursor.value,onHover:bar=>{hover.value=bar}})})}
function message(title:string,body:string){noticeTitle.value=title;noticeBody.value=body;noticeOpen.value=true}
function stopReplay(){if(replayTimer)clearInterval(replayTimer);replayTimer=undefined;replaying.value=false}
function regenerate(){stopReplay();candles.value=buildCandles(selected.value,timeframe.value);drawings.value=[];offset.value=0;schedule()}
async function pick(symbol:Match) {
  searchOpen.value = false
  search.value = ''
  await router.replace({query:{...route.query,symbol:`${symbol.exchange}:${symbol.ticker}`}})
}
async function loadQuery(){
 controller?.abort();busy.value=false;const id=++revision,raw=String(route.query.symbol||'SSE:000001').replace(/^(SZSE|SSE|BSE|HKEX|CSI|CNI)-/,'$1:'),full=/^\d{6}$/.test(raw)?`${raw.startsWith('6')?'SSE':'SZSE'}:${raw}`:raw
 if(!full){regenerate();return}
 const saved=symbols.value.find(s=>`${s.exchange}:${s.ticker}`===full||s.ticker===full)
 if(saved){if(saved!==selected.value || error.value || !candles.value.length){selected.value=saved;error.value='';regenerate()}return}
 if(/^(SZSE|SSE|BSE|HKEX|CSI|CNI):[A-Z0-9.]+$/.test(full)){
  controller?.abort();controller=new AbortController();busy.value=true;error.value='';candles.value=[];schedule()
  try{
   const snapshot=await securityChart(full,controller.signal)
   if(id!==revision)return
   const symbol:WorkSymbol={ticker:snapshot.ticker,name:snapshot.name,exchange:snapshot.exchange,price:snapshot.quote.last,change:snapshot.quote.change_percent,color:'#2962ff',snapshot};symbols.value.unshift(symbol);selected.value=symbol;timeframe.value='1D';regenerate();restoreChart(full)}catch{if(id===revision&&!controller.signal.aborted)error.value=`${full} 的行情暂不可用`}finally{if(id===revision)busy.value=false}
 }else{error.value=`未收录 ${full}`;candles.value=[];schedule()}
}
function chooseInterval(value:string){if(selected.value.snapshot&&['1h','4h'].includes(value)){message('周期暂未收录','可查看日线、周线和月线；分时走势可在股票概览查看。');return}timeframe.value=value;regenerate()}
function world(event:PointerEvent){const rect=canvas.value!.getBoundingClientRect(),m=metrics!;return{index:m.start+(event.clientX-rect.left-8)/(m.width-78)*m.count,price:m.maxPrice-(event.clientY-rect.top-m.plotTop)/(m.plotHeight-m.plotTop-20)*(m.maxPrice-m.minPrice)}}
function pointerDown(event:PointerEvent){if(!metrics||!candles.value.length)return;canvas.value?.setPointerCapture(event.pointerId);drag={x:event.clientX,offset:offset.value};if(tool.value!=='cursor'&&!locked.value){const point=world(event);draft.value={tool:tool.value,a:point,b:point}}}
function pointerMove(event:PointerEvent){if(!canvas.value||!metrics)return;const rect=canvas.value.getBoundingClientRect();cursor.value={x:event.clientX-rect.left,y:event.clientY-rect.top};if(drag){if(draft.value)draft.value.b=world(event);else offset.value=Math.max(0,Math.min(Math.max(0,candles.value.length-visible.value),drag.offset+Math.round((drag.x-event.clientX)/(metrics.width-78)*visible.value)))}schedule()}
function pointerUp(){if(draft.value)drawings.value.push(draft.value);draft.value=null;drag=null;schedule()}
function cancel(){draft.value=null;drag=null;cursor.value=null;schedule()}
function wheel(event:WheelEvent){visible.value=Math.max(25,Math.min(450,Math.round(visible.value*(event.deltaY>0?1.12:.9))));offset.value=Math.max(0,Math.min(offset.value,candles.value.length-visible.value));schedule()}
async function openSearch(){search.value='';searchOpen.value=true;await nextTick();searchInput.value?.focus()}
function favorite(){const code=selected.value.ticker;favorites.value=favorites.value.includes(code)?favorites.value.filter(s=>s!==code):[...favorites.value,code];try{localStorage.setItem('replica-favorites',JSON.stringify(favorites.value))}catch{message('收藏失败','当前浏览器存储不可用。')}}
// 配置按交易所和代码隔离，历史窗口改变时不套用旧坐标。
function restoreChart(symbol:string) {
  try {
    const state = JSON.parse(localStorage.getItem('replica-chart:'+symbol) || 'null')
    if (state?.symbol !== symbol || !['1D','1W','1M'].includes(state.timeframe)) return
    timeframe.value = state.timeframe
    regenerate()
    if (Number.isInteger(state.visible) && state.visible > 0) visible.value = state.visible
    if (state.start === selected.value.snapshot?.bars[0]?.date && Array.isArray(state.drawings)) {
      drawings.value = state.drawings.filter((d: Drawing) =>
        [d?.a,d?.b].every(point => Number.isFinite(point?.index) && Number.isFinite(point?.price)))
    }
    schedule()
  } catch { /* 本地配置损坏时继续展示真实行情。 */ }
}
function save(){try{localStorage.setItem('replica-chart:'+selected.value.exchange+':'+selected.value.ticker,JSON.stringify({start:selected.value.snapshot?.bars[0]?.date,symbol:`${selected.value.exchange}:${selected.value.ticker}`,timeframe:timeframe.value,visible:visible.value,drawings:drawings.value}));message('图表已保存','图表配置已保存在当前浏览器。')}catch{message('保存失败','当前浏览器存储不可用。')}}
async function exportImage(){if(!canvas.value)return;downloadHref.value=canvas.value.toDataURL('image/png');await nextTick();download.value?.click()}
async function fullscreen(){try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch{message('全屏','当前浏览器不支持全屏模式。')}}
function replay(){if(replaying.value){stopReplay();return}offset.value=Math.min(80,Math.max(0,candles.value.length-visible.value));replaying.value=true;replayTimer=setInterval(()=>{offset.value=Math.max(0,offset.value-1);schedule();if(!offset.value)stopReplay()},180)}
function range(count:number){visible.value=count;offset.value=0;schedule()}
watch(()=>route.query.symbol,()=>void loadQuery())
watch([chartType,sma,dark,visible,offset,hidden,locked,watchOpen,panel],()=>void nextTick(schedule))
onMounted(()=>{dark.value=document.documentElement.dataset.theme==='dark';try{favorites.value=JSON.parse(localStorage.getItem('replica-favorites')||'[]')}catch{};resize=new ResizeObserver(schedule);if(canvas.value)resize.observe(canvas.value);theme=new MutationObserver(()=>{dark.value=document.documentElement.dataset.theme==='dark';schedule()});theme.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});const tick=()=>{clock.value=new Date().toLocaleTimeString('zh-CN',{timeZone:'UTC'})+' UTC'};tick();clockTimer=setInterval(tick,1000);void loadQuery()})
onBeforeUnmount(()=>{activeChartContext.value=null;revision++;controller?.abort();resize?.disconnect();theme?.disconnect();if(frame)cancelAnimationFrame(frame);if(clockTimer)clearInterval(clockTimer);stopReplay()})
</script>
<template>
<section v-if="!selected.snapshot" class="px-8 pt-32 text-ink" role="status">
  <p>{{ error||'正在加载证券日线…' }}</p>
  <Primitive v-if="error" as="button" class="rounded-lg border-0 bg-hovered p-3 text-ink" @click="loadQuery">重试</Primitive>
</section>
<main v-show="selected.snapshot" class="native-chart" :class="{ 'chart-copilot-split': copilotOpen && !copilotOverlay }" data-vue-page="chart">
 <header class="chart-toolbar"><button id="symbol-search" @click="openSearch"><Search :size="20" /> <strong>{{selected.ticker}}</strong></button><span class="divider"/><div class="timeframes" aria-label="时间周期"><button v-for="[value,label] in intervals" :key="value" :aria-pressed="timeframe===value" @click="chooseInterval(value!)">{{label}}</button></div><span class="divider"/><button data-cursor-hint="切换图表类型" aria-description="切换图表类型" aria-label="切换图表类型" @click="chartType=chartType==='candles'?'line':'candles'"><component :is="chartType==='candles'?ChartCandlestick:ChartLine" :size="20" /> <span>{{chartType==='candles'?'蜡烛图':'折线图'}}</span></button><button :aria-pressed="sma" @click="sma=!sma"><ChartNoAxesCombined :size="20" /> <span>指标</span></button><button @click="message('预警','未连接实时行情或推送服务。')"><BellPlus :size="20" /> <span>预警</span></button><button :aria-pressed="replaying" @click="replay"><Rewind :size="20" /> <span>回放</span></button><div class="spacer"/><small class="demo">历史行情</small><button data-cursor-hint="全屏" aria-description="全屏" aria-label="全屏" @click="fullscreen"><Maximize :size="20" /></button><button data-cursor-hint="下载图表" aria-description="下载图表" aria-label="下载图表" @click="exportImage"><Camera :size="20" /></button><button class="save" @click="save">保存</button>
 </header>
 <div class="workspace"><aside class="drawingbar" aria-label="绘图工具"><button :data-cursor-hint="label" :aria-description="label" v-for="[value,icon,label] in tools" :key="value" :aria-label="label" :aria-pressed="tool===value" @click="tool=value!"><component :is="icon" :size="21" /></button><hr/><button data-cursor-hint="清除画线" aria-description="清除画线" aria-label="清除画线" @click="drawings=[];schedule()"><Trash2 :size="20" /></button><button data-cursor-hint="锁定画线" aria-description="锁定画线" aria-label="锁定画线" :aria-pressed="locked" @click="locked=!locked"><component :is="locked?Lock:LockOpen" :size="20" /></button><button data-cursor-hint="显示或隐藏画线" aria-description="显示或隐藏画线" aria-label="显示或隐藏画线" :aria-pressed="hidden" @click="hidden=!hidden"><component :is="hidden?EyeOff:Eye" :size="20" /></button><div class="spacer"/><RouterLink data-cursor-hint="首页" aria-description="首页" aria-label="首页" to="/"><House :size="20" /></RouterLink><button data-cursor-hint="帮助" aria-description="帮助" aria-label="帮助" @click="message('图表操作','滚轮缩放，拖动平移；左侧工具支持趋势线、水平线和斐波那契回撤。')"><CircleHelp :size="20" /></button></aside>
 <section class="chart-column"><div class="chart-surface"><canvas ref="canvas" aria-label="交互式行情图表" @wheel.prevent="wheel" @pointerdown="pointerDown" @pointermove="pointerMove" @pointerup="pointerUp" @pointercancel="cancel" @pointerleave="!drag&&cancel()"/><div v-if="!error && !busy" class="chart-legend"><div><strong>{{selected.name}}</strong> · {{intervalLabel}} · {{selected.exchange}} <span class="up">●</span></div><div v-if="hover" class="ohlc" :class="hover.close>=hover.open?'up':'down'">开 {{number(hover.open)}}　高 {{number(hover.high)}}　低 {{number(hover.low)}}　收 {{number(hover.close)}}</div><div v-if="quote?.bid!=null || quote?.ask!=null" class="quote-buttons"><span class="sell">{{number(quote?.bid)}}</span><span class="spread">{{quote?.ask!=null&& quote?.bid!=null?number(quote.ask-quote.bid) :'—'}}</span><span class="buy">{{number(quote?.ask)}}</span></div><small>成交量 <b>{{hover?amount(hover.volume):'—'}}</b></small><small v-if="sma">二十周期简单均线</small></div><span class="watermark">FiReT</span><span class="chart-hint">{{tool==='cursor'?'滚轮缩放 · 拖动平移':'在图表上拖动即可绘图'}}</span><div v-if="busy||error" class="chart-state"><p>{{busy?'加载中…':error}}</p><button v-if="error" @click="openSearch">选择品种</button><button v-if="error" @click="loadQuery">重试</button></div></div>
 <div class="ranges"><button v-for="[label,count] in ranges" :key="label" :aria-pressed="visible===count" @click="range(count)">{{label}}</button><div class="spacer"/><small>{{clock}}</small><button @click="range(160)">自动</button></div><nav class="bottom-tabs"><button v-for="[value,label] in [['watch','股票筛选器'],['pine','脚本编辑器'],['strategy','策略测试器'],['trading','交易面板']]" :key="value" :aria-pressed="panel===value" @click="panel=panel===value?'':value!">{{label}}</button><div class="spacer"/><button data-cursor-hint="展开或收起底部面板" aria-description="展开或收起底部面板" aria-label="展开或收起底部面板" @click="panel=panel?'':'watch'"><ChevronUp :size="20" /></button></nav><section v-if="panel" class="bottom-panel"><p>{{panelText[panel]}}</p><RouterLink v-if="panel==='watch'" to="/screener">打开股票筛选器 <ArrowUpRight :size="20" /></RouterLink></section></section>
 <aside v-if="watchOpen" class="watchlist"><header><strong>自选列表</strong><button data-cursor-hint="添加品种" aria-description="添加品种" aria-label="添加品种" @click="openSearch"><Plus :size="20" /></button><button data-cursor-hint="收起自选列表" aria-description="收起自选列表" aria-label="收起自选列表" @click="watchOpen=false"><ChevronRight :size="20" /></button></header><div class="watch-head"><span>品种</span><span>最新价</span><span>涨跌幅</span></div><button v-for="symbol in symbols" :key="symbol.exchange+symbol.ticker" class="watch-row" :aria-pressed="selected.exchange===symbol.exchange && selected.ticker===symbol.ticker" @click="pick(symbol)"><span><i :style="{background:symbol.color}">{{symbol.ticker[0]}}</i>{{symbol.ticker}}</span><span>{{number(symbol.price)}}</span><span :class="symbol.change>=0?'up':'down'">{{symbol.change>0?'+':''}}{{symbol.change.toFixed(2)}}%</span></button><section v-if="!error" class="instrument-card"><header><i :style="{background:selected.color}">{{selected.ticker[0]}}</i><strong>{{selected.ticker}}</strong><button data-cursor-hint="切换收藏" aria-description="切换收藏" aria-label="切换收藏" @click="favorite"><Star :size="18" :fill="favorites.includes(selected.ticker)?'currentColor':'none'"/></button></header><h2>{{selected.name}}</h2><p>{{selected.snapshot?`${fundamentals.sector||'股票'} · ${fundamentals.industry||'中国市场'}`:selected.exchange}}</p><RouterLink :to="detailsPath">概述　<ArrowUpRight :size="20" /></RouterLink><div class="detail-price"><strong>{{number(selected.price)}}</strong><small>{{selected.snapshot?.currency||'美元'}}</small></div><span :class="selected.change>=0?'up':'down'">{{selected.change>0?'+':''}}{{selected.change.toFixed(2)}}%</span><p class="demo-note">收盘 · {{selected.snapshot?.bars.at(-1)?.date}}</p><hr/><h3>关键数据</h3><dl><dt>总市值</dt><dd>{{amount(fundamentals.market_cap_basic)}}</dd><dt>成交量</dt><dd>{{amount(quote?.volume)}}</dd><dt>市盈率</dt><dd>{{number(fundamentals.price_earnings_ttm)}}</dd><dt>股息率</dt><dd>{{fundamentals.dividends_yield==null?'—':number(fundamentals.dividends_yield)+'%'}}</dd></dl></section></aside>
 <Transition name="copilot-fade">
   <div id="chart-copilot-slot" v-show="copilotOpen" class="copilot-panel" :class="{overlay:copilotOverlay}" :style="copilotOverlay ? copilotFloatingStyle : undefined" />
 </Transition>
 <aside class="rightbar"><button data-cursor-hint="自选列表" aria-description="自选列表" aria-label="自选列表" :aria-pressed="watchOpen" @click="toggleWatchlist"><List :size="20" /></button><button data-cursor-hint="AI 助手" aria-description="AI 助手" aria-label="AI 助手" :aria-pressed="copilotOpen" @click="toggleCopilot"><Sparkles :size="20" /></button><button data-cursor-hint="预警" aria-description="预警" aria-label="预警" @click="message('预警','未连接实时行情或推送服务。')"><BellPlus :size="20" /></button><RouterLink data-cursor-hint="新闻" aria-description="新闻" aria-label="新闻" to="/news-flow/"><Newspaper :size="20" /></RouterLink><button data-cursor-hint="日历" aria-description="日历" aria-label="日历" @click="message('财经日历','暂无日历事件。')"><CalendarDays :size="20" /></button></aside></div>
 <DialogRoot v-model:open="searchOpen">
  <DialogPortal>
   <DialogOverlay class="firet-dialog-overlay" />
   <DialogContent class="firet-dialog-content chart-reka-dialog" aria-describedby="">
    <div class="chart-dialog-head"><DialogTitle as="h2">搜索品种</DialogTitle><DialogClose class="dialog-close-btn" aria-label="关闭"><X :size="18" /></DialogClose></div>
    <input ref="searchInput" v-model="search" class="chart-dialog-input" aria-label="搜索品种" placeholder="搜索品种或公司"/>
    <div class="chart-dialog-list">
     <button v-for="symbol in results" :key="symbol.exchange+symbol.ticker" type="button" class="symbol-result" @click="pick(symbol)"><strong>{{symbol.ticker}}</strong><span>{{symbol.name}}</span><small>{{symbol.exchange}}</small></button>
     <p v-if="searching" role="status">搜索中…</p><p v-else-if="failed">搜索服务暂不可用</p><p v-else-if="!results.length">未找到相关品种</p>
    </div>
   </DialogContent>
  </DialogPortal>
 </DialogRoot>
 <DialogRoot v-model:open="noticeOpen">
  <DialogPortal>
   <DialogOverlay class="firet-dialog-overlay" />
   <DialogContent class="firet-dialog-content chart-reka-dialog" aria-describedby="">
    <div class="chart-dialog-head"><DialogTitle as="h2">{{noticeTitle}}</DialogTitle><DialogClose class="dialog-close-btn" aria-label="关闭"><X :size="18" /></DialogClose></div>
    <p class="chart-dialog-body">{{noticeBody}}</p>
   </DialogContent>
  </DialogPortal>
 </DialogRoot>
 <a ref="download" :href="downloadHref" :download="`${selected.ticker}-chart.png`" hidden/>
</main>
</template>
<style scoped>
@media (min-width: 801px) {
  /* 分栏展开时图表工具栏为助手和右侧工具条留出空间。 */
  .native-chart.chart-copilot-split > .chart-toolbar { margin-right: calc(var(--copilot-split-width) + 42px); }
}
.workspace { position: relative; }
.copilot-panel { width: var(--copilot-split-width); flex: none; min-height: 0; }
.copilot-panel.overlay { position: absolute; top: 0; bottom: 0; right: 42px; z-index: 4; width: min(420px, calc(100% - 42px)); box-shadow: -8px 0 24px #0003; }
.rightbar button[aria-pressed=true] { color: #637aff; background: #637aff20; }
@media (max-width: 800px) {
 .copilot-panel, .copilot-panel.overlay { position: absolute; top: 0; bottom: 0; right: 34px; z-index: 4; width: min(420px, calc(100% - 34px)); box-shadow: -8px 0 24px #0003; }
}
.native-chart :is(button,a) svg{vertical-align:middle;flex-shrink:0;stroke-width:1.6}

.native-chart{padding-top:var(--site-header-height,64px);height:100dvh;box-sizing:border-box;background:var(--color-bg-primary,#000);color:var(--color-text-primary);font-family:-apple-system,BlinkMacSystemFont,'Trebuchet MS',Roboto,Ubuntu,sans-serif;display:flex;flex-direction:column;font-size:13px}.native-chart button,.native-chart a{color:inherit;background:none;border:0;font:inherit;cursor:pointer;text-decoration:none}.native-chart button{border-radius:8px;padding:8px}.chart-toolbar{height:48px;min-height:48px;display:flex;align-items:center;gap:4px;border-bottom:1px solid #787b8635;padding:0 8px;overflow:auto;white-space:nowrap}.timeframes{display:flex}.divider{height:22px;width:1px;background:#787b8630;margin:0 4px}.spacer{flex:1}.demo{color:var(--color-text-secondary)}.save{background:#2962ff!important;color:white!important;padding:7px 16px!important}.workspace{display:flex;flex:1;min-height:0}.drawingbar,.rightbar{width:48px;min-width:48px;display:flex;flex-direction:column;align-items:center;padding:6px 0;gap:6px;border-right:1px solid #787b8635}.drawingbar button,.rightbar button{font-size:22px;width:36px;height:36px;padding:4px}.drawingbar hr{width:24px;border:0;border-top:1px solid #787b8635}.drawingbar a,.rightbar a{padding:8px}.rightbar{width:42px;min-width:42px;border-right:0;border-left:1px solid #787b8635}.chart-column{flex:1;min-width:0;display:flex;flex-direction:column}.chart-surface{position:relative;flex:1;min-height:160px;overflow:hidden}.chart-surface canvas{width:100%;height:100%;display:block;touch-action:none}.chart-legend{position:absolute;top:12px;left:12px;display:flex;flex-direction:column;gap:8px;pointer-events:none;max-width:calc(100% - 75px);font-size:13px}.chart-legend strong{font-size:15px;font-weight:600}.ohlc{font-size:12px;white-space:nowrap}.chart-legend small{font-size:12px;color:var(--color-text-secondary)}.quote-buttons{display:flex;gap:8px;align-items:center}.quote-buttons .sell,.quote-buttons .buy{border:1px solid #f23645;border-radius:5px;color:#f23645;padding:5px 10px;font-weight:600;font-size:12px}.quote-buttons .buy{border-color:#2962ff;color:#2962ff}.spread{font-size:11px;color:var(--color-text-secondary)}.watermark{position:absolute;bottom:30px;left:16px;opacity:.15;font-size:24px;font-weight:700;pointer-events:none}.chart-hint{position:absolute;bottom:32px;left:50%;transform:translateX(-50%);font-size:11px;opacity:.55;pointer-events:none;white-space:nowrap}.ranges{min-height:36px;display:flex;align-items:center;gap:2px;border-top:1px solid #787b8628;overflow:auto;white-space:nowrap}.ranges button{padding:6px 8px;font-size:12px}.ranges small{color:var(--color-text-secondary);font-size:11px}.bottom-tabs{display:flex;min-height:38px;gap:8px;border-top:1px solid #787b8635;overflow:auto;white-space:nowrap}.bottom-tabs button{padding:8px 12px;font-size:12px}.bottom-panel{height:120px;border-top:1px solid #787b8635;padding:16px;font-size:13px}.bottom-panel p{color:var(--color-text-secondary)}.bottom-panel a{color:#2962ff}.watchlist{width:286px;min-width:286px;border-left:1px solid #787b8635;overflow:auto}.watchlist header{display:flex;gap:8px;align-items:center;padding:8px 12px}.watchlist header strong{margin-right:auto;font-size:14px}.watch-head,.watch-row{display:grid!important;grid-template-columns:1.15fr 1fr .85fr;align-items:center;width:100%;text-align:right}.watch-head{color:var(--color-text-secondary);font-size:11px;border-block:1px solid #787b8625;padding:8px 10px;box-sizing:border-box}.watch-head>span:first-child{text-align:left}.watch-row{height:34px;padding:4px 8px!important;border-radius:8px}.watch-row>span{font-size:12px;white-space:nowrap}.watch-row>span:first-child{display:flex;align-items:center;gap:5px;text-align:left;font-weight:600}.watch-row[aria-pressed=true]{outline:1px solid #2962ff;outline-offset:-1px}i{display:inline-grid;place-items:center;width:20px;height:20px;border-radius:50%;font-style:normal;color:white;font-size:11px}.instrument-card{padding:18px 14px;border-top:1px solid #787b8630;margin-top:18px}.instrument-card header{padding:0}.instrument-card h2{font-size:18px;line-height:24px;font-weight:600;margin:14px 0 8px}.instrument-card p{color:var(--color-text-secondary);font-size:12px}.instrument-card>a{font-size:12px}.detail-price{display:flex;align-items:baseline;gap:8px;margin:22px 0 8px}.detail-price strong{font-size:32px;font-weight:600}.detail-price small{font-size:12px}.demo-note{margin:16px 0}.instrument-card hr{border:0;border-top:1px solid #787b8630;margin:20px 0}.instrument-card h3{font-size:14px;font-weight:600}.instrument-card dl{display:grid;grid-template-columns:1fr 1fr;gap:16px;font-size:12px}.instrument-card dt{color:var(--color-text-secondary)}.instrument-card dd{text-align:right;margin:0}.up{color:#089981}.down{color:#f23645}.chart-state{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;gap:12px;background:var(--color-bg-primary)}.chart-state button{border:1px solid #787b8640}.chart-dialog{width:min(520px,calc(100vw - 40px));box-sizing:border-box;padding:28px;border:1px solid #787b8640;border-radius:12px;background:var(--color-bg-primary);color:var(--color-text-primary);max-height:80dvh;overflow:auto}.chart-dialog::backdrop{background:#0008;backdrop-filter:blur(3px)}.chart-dialog h2{font-size:24px;font-weight:600;margin:0 0 24px}.chart-dialog p{font-size:14px;line-height:24px}.chart-dialog>.close{position:absolute;right:12px;top:8px;font-size:24px}.chart-dialog>input{width:100%;box-sizing:border-box;background:none;border:1px solid #787b8640;color:inherit;font:inherit;border-radius:8px;padding:12px;margin-bottom:16px}.symbol-result{width:100%;display:flex;align-items:center;gap:16px;text-align:left;padding:14px 8px!important;border-bottom:1px solid #787b8625!important}.symbol-result strong{min-width:64px}.symbol-result small{margin-left:auto;color:var(--color-text-secondary)}:focus-visible{outline:2px solid #2962ff;outline-offset:-2px}@media(max-width:1000px){.watchlist{width:240px;min-width:240px}.chart-toolbar>button>span{display:none}.chart-toolbar .demo{display:none}.timeframes button{font-size:12px;padding:8px 5px}}@media(max-width:700px){.watchlist{position:absolute;right:42px;top:calc(var(--site-header-height,64px) + 48px);bottom:0;background:var(--color-bg-primary);z-index:3;width:250px;min-width:250px;box-shadow:-8px 0 20px #0003}.drawingbar{width:38px;min-width:38px}.rightbar{width:34px;min-width:34px}.drawingbar button,.rightbar button{width:30px}.chart-toolbar{overflow:auto}.chart-toolbar .spacer{display:none}.chart-legend{font-size:11px}.ohlc{font-size:10px}.chart-legend strong{font-size:13px}.chart-hint{display:none}.ranges small{display:none}.bottom-tabs{gap:0}.bottom-tabs button{padding:8px;font-size:11px}}
@media(max-width:800px){.copilot-panel,.copilot-panel.overlay{position:absolute;top:0;bottom:0;right:42px;z-index:4;width:min(420px, calc(100% - 42px));box-shadow:-8px 0 24px #0003}}
@media(max-width:700px){.copilot-panel,.copilot-panel.overlay{right:34px;width:min(420px, calc(100% - 34px))}}
.copilot-panel.overlay { box-shadow: 0 10px 36px #0004, 0 0 0 1px color-mix(in srgb, var(--color-text-primary) 14%, transparent); }
</style>
<style>
.chart-reka-dialog { width: min(520px, calc(100vw - 40px)); padding: 22px 24px; max-height: 80dvh; display: flex; flex-direction: column; }
.chart-dialog-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; }
.chart-dialog-head h2 { font-size: 20px; font-weight: 600; margin: 0; }
.chart-dialog-input { width: 100%; box-sizing: border-box; background: transparent; border: 1px solid color-mix(in srgb, var(--color-text-primary, #131722) 18%, transparent); color: inherit; font: inherit; border-radius: 10px; padding: 10px 12px; margin-bottom: 12px; outline: none; }
.chart-dialog-input:focus { border-color: #2962ff; }
.chart-dialog-list { overflow: auto; max-height: 50vh; }
.chart-dialog-list .symbol-result { width: 100%; display: flex; align-items: center; gap: 14px; text-align: left; padding: 12px 10px; border: 0; border-bottom: 1px solid #787b8625; background: none; color: inherit; font: inherit; border-radius: 8px; cursor: pointer; }
.chart-dialog-list .symbol-result:hover { background: var(--control-hover, #f0f0f0); }
.chart-dialog-list .symbol-result strong { min-width: 64px; font-variant-numeric: tabular-nums; }
.chart-dialog-list .symbol-result small { margin-left: auto; color: var(--color-text-secondary, #787b86); }
.chart-dialog-body { font-size: 14px; line-height: 1.65; margin: 0; color: var(--color-text-secondary, #787b86); }
</style>
