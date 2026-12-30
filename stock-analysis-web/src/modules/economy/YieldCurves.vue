<script setup lang="ts">
import { computed, ref, onBeforeUnmount, onMounted } from 'vue'
import { TabsList, TabsRoot, TabsTrigger } from 'reka-ui'
import { requestRaw } from '../../platform/http'

interface Curve { days:number; date:string; values:number[] }
const curves = ref<(Curve & { color:string; visible:boolean; label:string })[]>([])
const terms = ['3M','6M','1Y','3Y','5Y','7Y','10Y','30Y']
const mode = ref('chart'), status = ref('正在加载中债国债收益率曲线…')
const controller = new AbortController()
// 使用中债实际披露期限，节假日向前取最近观察日。
onMounted(async () => {
  try {
    const { data } = await requestRaw<{data: Curve[]}>({url:'/market/public/yield', signal:controller.signal, timeout:25000})
    curves.value = data.data.map(row => ({ ...row, visible:true, color:row.days===0?'#2962ff':row.days===30?'#f7525f':'#ff9800',
      label:row.days===0?'最近披露':row.days===30?'30天前':'365天前' }))
    status.value = '来源 · 中债国债收益率曲线'
  } catch { status.value = '中债收益率暂不可用' }
})
onBeforeUnmount(() => controller.abort())
const levels = computed(() => {
  const values = curves.value.flatMap(row => row.values)
  const start = Math.floor(Math.min(...values)*2)/2
  const end = Math.ceil(Math.max(...values)*2)/2
  return Array.from({length: Math.round((end-start)*2)+1},(_,i)=>start+i/2)
})
const y = (value:number) => 300-(value-levels.value[0]!)*260/((levels.value.at(-1)!-levels.value[0]!)||1)
const lines = computed(()=>curves.value.filter(curve=>curve.visible).map(curve=>({...curve,points:curve.values.map((value,index)=>`${60+index*120},${y(value)}`).join(' ')})))
</script>
<template><p role="status">{{status}}</p><template v-if="curves.length"><TabsRoot v-model="mode"><TabsList class="yield-tabs" aria-label="收益率视图"><TabsTrigger value="chart">图表</TabsTrigger><TabsTrigger value="map">地图</TabsTrigger></TabsList></TabsRoot><div class="yield-chart"><svg v-if="mode==='chart'" viewBox="0 0 960 360" role="img" aria-label="中国国债期限收益率曲线"><g v-for="level in levels" :key="level"><line x1="55" x2="920" :y1="y(level)" :y2="y(level)" stroke="#787b8625"/><text x="5" :y="y(level)+5">{{level}}%</text></g><text v-for="(term,index) in terms" :key="term" :x="50+index*120" y="345">{{term}}</text><polyline v-for="line in lines" :key="line.date" :points="line.points" fill="none" :stroke="line.color" stroke-width="3"/></svg><div v-else class="yield-map"><strong>中国</strong><span>{{curves[0]?.values[6]}}%</span><small>10年国债收益率 · {{curves[0]?.date}}</small></div></div><h2>比较收益率</h2><div class="yield-table"><table><thead><tr><th>国家/地区</th><th>日期</th><th v-for="term in terms" :key="term">{{term}}</th></tr></thead><tbody><tr v-for="curve in curves" :key="curve.date"><td><label><input v-model="curve.visible" type="checkbox"/><i :style="{background:curve.color}"/>中国</label></td><td>{{curve.label}}：{{curve.date}}</td><td v-for="(value,index) in curve.values" :key="index">{{value.toFixed(3)}}%</td></tr></tbody></table></div><p class="yield-note">已展示中债国债全部可用观察期。</p></template></template>
<style scoped>.yield-tabs{display:inline-flex;gap:8px;margin-bottom:24px}.yield-tabs button{border:0;border-radius:20px;padding:8px 16px;background:var(--color-bg-secondary,#787b8620);color:inherit;font:inherit;cursor:pointer}.yield-tabs [data-state=active]{background:var(--color-text-primary,#fff);color:var(--color-bg-primary,#000)}.yield-chart{height:380px}.yield-chart svg{width:100%;height:100%}.yield-chart text{fill:var(--color-text-secondary);font-size:13px}.yield-map{height:100%;display:flex;align-items:center;justify-content:center;flex-direction:column;background:#2962ff18;border-radius:12px;gap:16px}.yield-map strong{font-size:30px}.yield-map span{font-size:48px;color:#2962ff}.yield-map small{color:var(--color-text-secondary)}h2{font-size:18px;font-weight:600;line-height:24px;margin:48px 0 24px}.yield-table{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px;white-space:nowrap}th,td{text-align:right;padding:20px 14px;border-bottom:1px solid var(--color-border,#787b8630)}th{font-weight:400;color:var(--color-text-secondary)}th:first-child,td:first-child{text-align:left}td label{display:flex;gap:8px;align-items:center}i{height:8px;width:8px;border-radius:50%}.yield-note{margin-top:16px;font-size:13px;color:var(--color-text-secondary)}</style>
