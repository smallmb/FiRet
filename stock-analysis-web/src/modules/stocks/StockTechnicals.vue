<script setup lang="ts">

import { Info } from '@lucide/vue'
import { ToggleGroupItem, ToggleGroupRoot, Primitive } from 'reka-ui'
import SectionLink from '../../components/ui/SectionLink.vue'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { getPageIndicators, getPageTechnicalRating, type StoredIndicator, type StoredRating } from './stock-page-api'
import { stockNumber } from './stock-page-model'
const props = defineProps<{ symbol: string; compact?: boolean }>()
const interval = ref('1D'), rating = ref<StoredRating | null>(null), items = ref<StoredIndicator[]>([]), busy = ref(false), error = ref('')
// 只提供后端可以核验的技术周期。
const intervals = [['1D','日线'],['1W','周线'],['1M','月线']] as const
const groups = computed(() => (props.compact ? [['overall','总结']] : [['oscillator','震荡指标'],['overall','总结'],['ma','移动平均线']]).map(([key,label]) => {
  const row = rating.value, counts = key === 'ma' ? [row?.ma_sell,row?.ma_neutral,row?.ma_buy] : key === 'oscillator' ? [row?.oscillator_sell,row?.oscillator_neutral,row?.oscillator_buy] : [row?.overall_sell,row?.overall_neutral,row?.overall_buy]
  const total = counts.reduce<number>((sum,value)=>sum+(value ?? 0),0)
  const score = !total ? null : key === 'overall' ? row!.overall_score : ((counts[2] ?? 0) - (counts[0] ?? 0))/total
  return {key,label,counts,score,caption:score == null ? '—':score < -.5 ? '强烈卖出':score < -.1 ? '卖出':score <= .1 ? '中立':score <= .5 ? '买入':'强烈买入'}
}))
const tables = computed(()=>[['震荡指标',items.value.filter(row=>!/^(SMA|EMA)\d+$/.test(row.indicator_code))],['移动平均线',items.value.filter(row=>/^(SMA|EMA)\d+$/.test(row.indicator_code))]] as const)
let controller:AbortController|undefined,revision=0
function arc(index:number) { const point=(degree:number)=>[90+70*Math.cos(degree*Math.PI/180),90-70*Math.sin(degree*Math.PI/180)].join(' ');return `M ${point(180-index*36-1.5)} A 70 70 0 0 1 ${point(180-(index+1)*36+1.5)}` }
// 概览与明细只使用同日、同周期、同复权及同计算版本的技术结果。
async function load() {
  const id=++revision;controller?.abort();const current=controller=new AbortController();busy.value=true;error.value='';rating.value=null;items.value=[]
  if(!['1D','1W','1M'].includes(interval.value)){busy.value=false;return}
  try {const [summary,details]=await Promise.all([getPageTechnicalRating(props.symbol,interval.value,current.signal),getPageIndicators(props.symbol,interval.value,current.signal)]);if(id!==revision)return
    if(summary.interval===interval.value)rating.value=summary.rating
    if(rating.value && details.as_of===rating.value.as_of && details.interval===interval.value)items.value=details.items.filter(item=>item.calculation_version===rating.value!.calculation_version&&item.adjust_mode===rating.value!.adjust_mode)
  }catch(err){if(id===revision&&!current.signal.aborted){console.warn('[StockTechnicals] Failed to load technicals:',err);error.value='技术指标暂不可用'}}finally{if(id===revision)busy.value=false}
}
watch([()=>props.symbol,interval],load,{immediate:true});onBeforeUnmount(()=>{revision++;controller?.abort()})
</script>
<template>
  <section class="stock-technicals" :aria-busy="busy"><header><SectionLink small :title="compact?'技术指标':'指标概览'" :to="compact?'/symbols/'+symbol.replace(':','-')+'/technicals/':undefined"/><span :data-cursor-hint="`FiReT ${rating?.calculation_version || ''} · ${rating?.as_of || ''} · 不复权；综合分为全部有效信号均值。TradingView 对震荡与均线两组等权。`" :aria-description="`FiReT ${rating?.calculation_version || ''} · ${rating?.as_of || ''} · 不复权；综合分为全部有效信号均值。TradingView 对震荡与均线两组等权。`" tabindex="0" class="technical-info" aria-label="技术指标计算口径"><Info :size="16"/></span></header><ToggleGroupRoot type="single" aria-label="技术周期" class="technical-intervals" :model-value="interval" @update:model-value="value=>{if(value)interval=String(value)}">
  <ToggleGroupItem v-for="[key,label] in intervals" :key="key" :value="key" :data-interval="key" :aria-selected="interval===key">{{ label }}</ToggleGroupItem>
</ToggleGroupRoot><p v-if="error" class="technical-empty" role="alert">{{ error }} <Primitive as="button" @click="load">重试</Primitive></p><div class="technical-gauges" :class="{compact}"><section v-for="group in groups" :key="group.key" :class="{ summary: group.key==='overall' }"><h3>{{ group.label }}</h3><svg viewBox="0 0 180 110" aria-hidden="true"><path v-for="(color,i) in ['#f23645','#f8828c','#787b86','#6a9bf5','#2962ff']" :key="color" :d="arc(i)" :stroke="color" stroke-width="11" fill="none"/><line v-if="group.score!=null" x1="90" y1="90" x2="90" y2="35" :transform="`rotate(${group.score*90},90,90)`" stroke="currentColor" stroke-width="3"/><circle cx="90" cy="90" r="5" fill="currentColor"/></svg><strong>{{ busy ? '…':group.caption }}</strong><div class="technical-counts"><span v-for="(label,i) in ['卖出','中立','买入']" :key="label"><b>{{ group.counts[i] ?? '—' }}</b>{{ label }}</span></div></section></div><div v-if="!compact" class="technical-tables"><section v-for="[label,rows] in tables" :key="label"><h3>{{ label }}</h3><table><thead><tr><th>名称</th><th>值</th><th>操作</th></tr></thead><tbody><tr v-for="row in rows" :key="row.indicator_code"><td>{{ row.indicator_code }}</td><td>{{ stockNumber(row.value) }}</td><td :class="{buy:row.signal===1,sell:row.signal===-1}">{{ row.signal==null?'—':['卖出','中立','买入'][row.signal+1] || '—' }}</td></tr></tbody></table><p v-if="!rows.length" class="technical-empty">{{ busy?'加载中…':'暂无指标' }}</p></section></div></section>
</template>
<style scoped>
header{display:flex;gap:16px;align-items:center;margin-bottom:24px}h2{font-size:28px;line-height:36px;font-weight:600;margin:0}.technical-tables h3{font-size:20px;line-height:28px;font-weight:600;margin:0 0 24px}.technical-info{margin-left:auto;color:var(--color-text-secondary);cursor:help}.technical-intervals{display:flex;gap:8px;overflow:auto;max-width:100%;margin-bottom:40px}.technical-intervals button,.technical-empty button{flex-shrink:0;white-space:nowrap;border:0;border-radius:6px;padding:6px 12px;background:transparent;color:inherit;font-size:16px;line-height:24px;cursor:pointer}.technical-intervals button[aria-selected=true]{background:color-mix(in srgb,var(--color-text-primary) 12%,var(--color-bg-primary));font-weight:600}.technical-gauges{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:32px;margin-bottom:56px}.technical-gauges.compact{grid-template-columns:1fr}.technical-gauges section{text-align:center}.technical-gauges h3{font-size:16px;line-height:24px;font-weight:600}.technical-gauges .summary strong{font-size:24px;line-height:28px}.technical-gauges .summary svg{width:min(100%,280px)}.technical-gauges svg{width:min(100%,240px);display:block;margin:auto}.technical-gauges strong{font-size:20px;line-height:24px;font-weight:600}.technical-counts{display:flex;justify-content:center;gap:24px;margin-top:24px;color:var(--color-text-secondary);font-size:16px;line-height:24px}.technical-counts b{display:block;color:var(--color-text-primary);font-size:20px;line-height:28px;font-weight:400;margin-bottom:6px;font-variant-numeric:tabular-nums}.technical-tables{display:grid;grid-template-columns:1fr 1fr;gap:32px}.technical-tables section{min-width:0}table{border-collapse:collapse;width:100%;font-size:14px;line-height:20px}td,th{text-align:right;padding:16px 8px;border-bottom:1px solid #787b8630;font-weight:400}td{font-variant-numeric:tabular-nums}th{font-size:12px;color:var(--color-text-secondary)}td:first-child,th:first-child{text-align:left}.buy{color:var(--color-up,#f23645)}.sell{color:var(--color-down,#089981)}.technical-empty{font-size:14px;color:var(--color-text-secondary);padding:20px 0}@media(max-width:800px){.technical-gauges,.technical-tables{grid-template-columns:1fr}.technical-gauges{gap:40px}}button:focus-visible{outline:2px solid #2962ff;outline-offset:-2px}
</style>
