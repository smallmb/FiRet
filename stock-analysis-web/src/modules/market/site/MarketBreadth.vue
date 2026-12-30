<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { Chart } from '@antv/g2'
import { number, percent, type Breadth } from './market-site-api'
const props=defineProps<{data:Breadth|null}>()
const host=ref<HTMLElement>(),metrics=computed(()=>props.data?.metrics || {})
const ratio=computed(()=>{const a=metrics.value.advancers_count,b=metrics.value.decliners_count;return a==null||b==null||!a&&!b?0:a/(a+b)*100})
let chart:Chart|undefined,observer:MutationObserver|undefined,version=0,disposed=false
async function render(){
  const current=++version;if(!host.value||disposed)return
  const {Chart}=await import('@antv/g2');if(disposed||current!==version)return
  chart?.destroy();chart=undefined
  const points=props.data?.chart || [];if(!points.length)return
  const data=points.flatMap((p,i)=>[...(p.newHigh==null?[]:[{date:p.label || p.date || p.time || String(i),type:'新高',value:p.newHigh}]),...(p.newLow==null?[]:[{date:p.label || p.date || p.time || String(i),type:'新低',value:-p.newLow}])])
  const css=getComputedStyle(document.documentElement)
  const up=css.getPropertyValue('--color-up').trim()||'#f23645'
  const down=css.getPropertyValue('--color-down').trim()||'#089981'
  chart=new Chart({container:host.value,autoFit:true,height:175})
  chart.options({type:'interval',data,encode:{x:'date',y:'value',color:'type'},scale:{color:{domain:['新高','新低'],range:[up,down]}},axis:{x:false,y:{title:false,labelFill:'#787b86'}},legend:false,animate:false,paddingTop:10,paddingBottom:20})
  await chart.render()
}
const schedule=()=>void render()
watch(()=>props.data,render,{deep:false});onMounted(()=>{void render();observer=new MutationObserver(schedule);observer.observe(document.documentElement,{attributes:true});window.addEventListener('firet:preferences-change',schedule)})
onBeforeUnmount(()=>{disposed=true;version++;window.removeEventListener('firet:preferences-change',schedule);observer?.disconnect();chart?.destroy()})
</script>
<template><div class="breadth"><div class="breadth-values"><span>上涨 <b>{{number(metrics.advancers_count)}}</b></span><span>下跌 <b>{{number(metrics.decliners_count)}}</b></span></div><div v-if="metrics.advancers_count != null && metrics.decliners_count != null" class="breadth-track"><span :style="{width:ratio+'%'}"/></div><div v-for="[key,label] in [['pct_above_sma50','高于50日均线'],['pct_above_sma200','高于200日均线']]" :key="key" class="ma-row"><span>{{label}}</span><strong>{{percent(metrics[key])}}</strong><div><span :style="{width:Math.max(0,Math.min(100,metrics[key]||0))+'%'}"/></div></div><h4>52周新高与新低</h4><div ref="host" class="breadth-chart"/><p v-if="!data" class="market-empty">暂无统计</p></div></template>
<style scoped>.breadth{border:1px solid color-mix(in srgb,var(--color-text-primary,#ddd) 10%,transparent);background:color-mix(in srgb,var(--color-text-primary,#ddd) 3%,transparent);border-radius:16px;padding:18px 20px}.breadth-values{display:flex;justify-content:space-between;font-size:12px;font-variant-numeric:tabular-nums}.breadth-values b{font-weight:500;margin-left:6px}.breadth-track{height:7px;background:var(--color-down,#089981);border-radius:4px;overflow:hidden;margin:10px 0 18px}.breadth-track>span{display:block;height:100%;background:var(--color-up,#f23645)}.ma-row{display:grid;grid-template-columns:1fr auto;gap:8px;font-size:12px;margin:14px 0;font-variant-numeric:tabular-nums}.ma-row strong{font-weight:400}.ma-row>div{grid-column:1/-1;background:#787b8620;height:5px;border-radius:4px;overflow:hidden}.ma-row>div>span{display:block;background:#2962ff;height:100%}h4{font-size:12px;font-weight:400;margin:18px 0 0}.breadth-chart{height:175px}.market-empty{font-size:14px;color:var(--color-text-secondary)}</style>
