<script setup lang="ts">
import { ArrowUpRight } from '@lucide/vue'
import { onBeforeUnmount,onMounted,ref,watch } from 'vue'
import { AreaSeries,ColorType,createChart,type IChartApi,type UTCTimestamp } from 'lightweight-charts'
import { getPageBars } from '../stocks/stock-page-api'
import { toChartTime } from '../market/chart-time'
const props=defineProps<{symbol:{code:string;name:string}}>()
const host=ref<HTMLElement>(),busy=ref(true),available=ref(false)
let chart:IChartApi|undefined,controller:AbortController|undefined,observer:MutationObserver|undefined,revision=0
// 关联图表只显示已存在的历史价格，缺失时仍保留原图表区域和分析入口。
async function load(){const id=++revision;controller?.abort();controller=new AbortController();busy.value=true;available.value=false;chart?.remove();chart=undefined
 try{const response=await getPageBars(props.symbol.code,'1D','none',controller.signal);if(id!==revision||!host.value)return
 const rows=response.data?.bars?.slice(-90).flatMap(row=>{const t=toChartTime(row.time),time=typeof t==='number'?t:Date.parse(t)/1000;return Number.isFinite(time)&&Number.isFinite(row.close)?[{time:time as UTCTimestamp,value:row.close}]:[]})||[]
 if(!rows.length)return;available.value=true;const css=getComputedStyle(document.documentElement);chart=createChart(host.value,{autoSize:true,layout:{background:{type:ColorType.Solid,color:css.getPropertyValue('--color-bg-primary').trim()},textColor:css.getPropertyValue('--color-text-secondary').trim(),fontSize:11},grid:{vertLines:{visible:false},horzLines:{color:'#787b8620'}},rightPriceScale:{borderVisible:false},timeScale:{borderVisible:false}});chart.addSeries(AreaSeries,{lineColor:'#2962ff',topColor:'#2962ff30',bottomColor:'#2962ff00',lineWidth:2}).setData(rows);chart.timeScale().fitContent()
 }catch{/* 缺少关联行情不影响正文阅读。 */}finally{if(id===revision)busy.value=false}}
watch(()=>props.symbol.code,load);onMounted(()=>{void load();observer=new MutationObserver(load);observer.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']})});onBeforeUnmount(()=>{revision++;controller?.abort();observer?.disconnect();chart?.remove()})
</script>
<template><section class="article-related-chart" :aria-busy="busy"><h3>{{ symbol.code.split(':')[1] }}图表</h3><div class="related-chart-frame"><div ref="host" class="related-chart-canvas"/><span v-if="!available" class="related-chart-status">{{ busy?'加载中…':symbol.name }}</span></div><RouterLink :to="`/chart/?symbol=${encodeURIComponent(symbol.code)}`">在图表中分析 <ArrowUpRight class="inline-block align-middle" :size="16" aria-hidden="true" /></RouterLink></section></template>
<style scoped>h3{font-size:20px;font-weight:600;line-height:28px;margin:0 0 20px}.related-chart-frame{position:relative;height:240px;border:1px solid #787b8630;border-radius:8px;overflow:hidden}.related-chart-canvas{height:240px}.related-chart-status{position:absolute;inset:0;display:grid;place-items:center;color:var(--color-text-secondary);font-size:14px;pointer-events:none}a{display:flex;justify-content:center;padding:12px;margin-top:12px;border:1px solid #787b8640;border-radius:8px;color:inherit;text-decoration:none;font-size:14px;line-height:20px}</style>
