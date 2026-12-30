<script setup lang="ts">

import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { createChart, AreaSeries, CandlestickSeries, ColorType, type IChartApi, type ISeriesApi, type Time } from 'lightweight-charts'
import { marketData } from './market-site-api'
import { toChartTime, buildTradingSessionWhitespace, mergeChartTimeline } from '../chart-time'
const props=defineProps<{symbol:string}>()
const host=ref<HTMLElement>(),period=ref('1天'),candles=ref(false),empty=ref(false),busy=ref(false),expanded=ref(false),ohlc=ref(false)
const periods=['1天','1个月','3个月','1年','5年','全部']
let chart:IChartApi|undefined,series:ISeriesApi<'Area'>|ISeriesApi<'Candlestick'>|undefined,abort:AbortController|undefined,observer:MutationObserver|undefined,resize:ResizeObserver|undefined,version=0
interface Bar {time:string|number;open:number;high:number;low:number;close:number}
let bars:Bar[]=[],whitespace:{time:Time}[]=[]
function paint(){
  if(!chart||!host.value)return
  if(series)chart.removeSeries(series)
  const dark=getComputedStyle(host.value).color
  chart.applyOptions({layout:{background:{type:ColorType.Solid,color:'transparent'},textColor:dark},grid:{vertLines:{visible:false},horzLines:{color:'#787b861a'}},rightPriceScale:{borderVisible:false},timeScale:{borderVisible:false,timeVisible:period.value==='1天'}})
  const rootCss=getComputedStyle(document.documentElement)
  const up=rootCss.getPropertyValue('--color-up').trim()||'#f23645'
  const down=rootCss.getPropertyValue('--color-down').trim()||'#089981'
  const rising=bars.length<2||bars[bars.length-1]!.close>=bars[0]!.close
  const line=rising?up:down
  if(candles.value&&ohlc.value){const s=chart.addSeries(CandlestickSeries,{upColor:up,downColor:down,wickUpColor:up,wickDownColor:down,borderVisible:false});s.setData(mergeChartTimeline(bars.map(b=>({...b,time:toChartTime(b.time) as Time})),whitespace));series=s}
  else {const s=chart.addSeries(AreaSeries,{lineColor:line,topColor:line+'44',bottomColor:line+'00',lineWidth:2});s.setData(mergeChartTimeline(bars.map(b=>({time:toChartTime(b.time) as Time,value:b.close})),whitespace));series=s}
  chart.timeScale().fitContent()
}
async function load(){
  abort?.abort();abort=new AbortController();const current=++version;busy.value=true
  try {const data=await marketData<{bars:Bar[];whitespace?:{time:Time}[];session_date?:string;active_session?:unknown}>(`indices/${encodeURIComponent(props.symbol)}/bars`,{period:period.value},abort.signal);if(current!==version)return;bars=[...new Map((data.bars || []).filter(b=>Number.isFinite(b.close)).map(b=>[String(toChartTime(b.time)),b])).values()].sort((a,b)=>{const x=toChartTime(a.time),y=toChartTime(b.time);return (typeof x==='number'?x:Date.parse(x)/1000)-(typeof y==='number'?y:Date.parse(y)/1000)});whitespace=period.value==='1天'?buildTradingSessionWhitespace(bars.map(b=>({...b,time:toChartTime(b.time)})),data.whitespace || [],data.session_date,props.symbol.startsWith('HKEX:')?'HK':'CN',data.active_session):[];empty.value=!bars.length;ohlc.value=bars.length>0&&bars.every(b=>b.open!=null&&Number.isFinite(b.open)&&Number.isFinite(b.high)&&Number.isFinite(b.low));paint()}
  catch(err){if(current===version&&!abort.signal.aborted){console.warn('[MarketPriceChart] Failed to load bars:',err);bars=[];empty.value=true;paint()}}
  finally{if(current===version)busy.value=false}
}
watch(()=>props.symbol,load);watch(period,load);watch(candles,()=>paint())
watch(expanded,async()=>{await nextTick();chart?.resize(host.value?.clientWidth || 600,expanded.value?Math.max(300,innerHeight-130):320);paint()})
function key(event:KeyboardEvent){if(event.key==='Escape')expanded.value=false}
onMounted(async()=>{await nextTick();if(!host.value)return;chart=createChart(host.value,{autoSize:false,width:host.value.clientWidth,height:320,handleScroll:true,handleScale:true});resize=new ResizeObserver(()=>chart?.resize(host.value?.clientWidth || 300,expanded.value?Math.max(300,innerHeight-130):320));resize.observe(host.value);observer=new MutationObserver(paint);observer.observe(document.documentElement,{attributes:true});window.addEventListener('firet:preferences-change',paint);void load()})
// 每个图表实例独立释放网络、尺寸监听和画布，切页不会遗留动画。
onMounted(()=>window.addEventListener('keydown',key))
onBeforeUnmount(()=>{version++;abort?.abort();window.removeEventListener('firet:preferences-change',paint);resize?.disconnect();observer?.disconnect();chart?.remove();window.removeEventListener('keydown',key)})
</script>
<template><Teleport to="body" :disabled="!expanded"><div class="price-chart" :class="{expanded}" :aria-busy="busy" :role="expanded?'dialog':undefined" :aria-modal="expanded?true:undefined"><div ref="host" class="price-canvas"/><p v-if="empty" class="chart-empty">暂无图表数据</p><div class="chart-controls"><div role="group" aria-label="图表周期"><button v-for="p in periods" :key="p" :aria-pressed="period===p" @click="period=p">{{p}}</button></div><button :data-cursor-hint="!ohlc?'暂无完整开高低收数据':undefined" :aria-description="!ohlc?'暂无完整开高低收数据':undefined" :aria-label="!ohlc?'暂无完整开高低收数据':undefined" :aria-pressed="candles" :disabled="!ohlc" @click="candles=!candles">{{candles?'K线':'面积图'}}</button><button @click="expanded=!expanded">{{expanded?'关闭':'全屏'}}</button></div></div></Teleport></template>
<style scoped>.price-chart{position:relative;min-width:0;background:var(--color-bg-primary);color:var(--color-text-primary)}.price-chart.expanded{position:fixed;inset:0;z-index:5000;padding:32px;box-sizing:border-box}.expanded .price-canvas{height:calc(100vh - 130px)}.price-canvas{height:320px;color:var(--color-text-secondary)}.chart-controls{display:flex;justify-content:space-between;gap:8px;padding-top:12px}.chart-controls>div{display:flex;gap:4px;overflow:auto}.chart-controls button{border:0;background:none;color:inherit;border-radius:6px;padding:7px 9px;white-space:nowrap;cursor:pointer;font-size:12px}.chart-controls button:disabled{opacity:.45;cursor:default}.chart-controls button[aria-pressed=true]{background:#787b8622}.chart-empty{position:absolute;top:40%;left:0;right:0;text-align:center;font-size:14px;color:var(--color-text-secondary);pointer-events:none}</style>
