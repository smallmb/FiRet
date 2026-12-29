<script setup lang="ts">
import { onMounted,onBeforeUnmount,ref,watch } from 'vue'
import type { IChartApi } from 'lightweight-charts'
import type { MacroPoint } from './economy-model'
const props=defineProps<{points:MacroPoint[];range?:string;height?:number;step?:boolean}>()
const host=ref<HTMLElement>(),failed=ref(false)
let chart:IChartApi|undefined,observer:ResizeObserver|undefined,theme:MutationObserver|undefined,visibility:IntersectionObserver|undefined,disposed=false,visible=false,version=0
// 图表靠近视口才加载；切换主题、指标和周期后重绘，卸载时释放画布及监听器。
async function draw(){
 const current=++version;if(!host.value || !visible || disposed)return
 chart?.remove();chart=undefined;if(!props.points.length)return
 try{const {createChart,LineSeries,LineType}=await import('lightweight-charts');if(current!==version||disposed||!host.value)return
 const css=getComputedStyle(document.documentElement);chart=createChart(host.value,{height:props.height||340,width:host.value.clientWidth,layout:{background:{color:'transparent'},textColor:css.getPropertyValue('--color-text-secondary').trim()||'#787b86',attributionLogo:false},grid:{vertLines:{visible:false},horzLines:{color:'#787b8622'}},rightPriceScale:{borderVisible:false},timeScale:{borderVisible:false},handleScroll:true,handleScale:true})
 const series=chart.addSeries(LineSeries,{color:'#2962ff',lineWidth:2,lineType:props.step?LineType.WithSteps:LineType.Simple,priceLineVisible:false,lastValueVisible:true})
 const years=props.range==='1年'?1:props.range==='5年'?5:props.range==='10年'?10:Infinity;const last=Number(props.points.at(-1)?.period_end.slice(0,4));const seen=new Map<string,number>();for(const point of props.points){const time=point.period_end?.slice(0,10);if(/^\d{4}-\d{2}-\d{2}$/.test(time)&&Number(time.slice(0,4))>=last-years)seen.set(time,point.value)}
 series.setData([...seen].sort(([a],[b])=>a.localeCompare(b)).map(([time,value])=>({time,value})));chart.timeScale().fitContent();failed.value=false
 }catch{if(!disposed)failed.value=true}
}
watch(()=>[props.points,props.range,props.step],draw)
onMounted(()=>{visibility=new IntersectionObserver(entries=>{visible=entries.some(entry=>entry.isIntersecting);if(visible)void draw()},{rootMargin:'400px'});if(host.value)visibility.observe(host.value);observer=new ResizeObserver(()=>{if(host.value)chart?.resize(host.value.clientWidth,props.height||340)});if(host.value)observer.observe(host.value);theme=new MutationObserver(draw);theme.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']})})
onBeforeUnmount(()=>{disposed=true;version++;chart?.remove();observer?.disconnect();visibility?.disconnect();theme?.disconnect()})
</script>
<template><div class="macro-chart" :style="{height:`${height||340}px`}"><div ref="host" class="canvas"/><p v-if="!points.length">暂无数据</p><p v-else-if="failed" role="alert">图表暂不可用</p></div></template>
<style scoped>.macro-chart{position:relative;min-width:0}.canvas{width:100%;height:100%}.macro-chart p{position:absolute;inset:0;display:grid;place-items:center;margin:0;font-size:14px;color:var(--color-text-secondary)}</style>
