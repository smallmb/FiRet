<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ToggleGroupRoot, ToggleGroupItem } from 'reka-ui'
import { ColorType, LineSeries, createChart, type Time, type BusinessDay } from 'lightweight-charts'
import { percent } from '../../market/site/market-site-api'
import type { StockBar } from '../../stocks/types'
import { seasonalYears } from './seasonal-model'

const props=defineProps<{daily:StockBar[];compact?:boolean;busy?:boolean}>()
const host=ref<HTMLElement>(), limit=ref('5')
const annual=computed(()=>seasonalYears(props.daily,new Date(Date.now()+8*3600000).getUTCFullYear()))
const visible=computed(()=>annual.value.slice(0,Number(limit.value)))
const colors=['#478aff','#00a995','#e89421','#b985ff','#f7525f','#2bbcd0','#ce62ad','#91ae32','#8f96ff','#bd8b67']
// 月份共用时间轴，实际所属年份由图例识别。切换周期或主题同步更新图表。
watch([host,visible],([el,years],_,cleanup)=>{
  if(!el||!years.length)return
  const chart=createChart(el,{autoSize:true,handleScale:false,handleScroll:false,
    layout:{background:{type:ColorType.Solid,color:'transparent'},textColor:getComputedStyle(el).color},
    grid:{vertLines:{visible:false},horzLines:{color:'#88888822'}},
    rightPriceScale:{borderVisible:false},timeScale:{borderVisible:false,tickMarkFormatter:(t:Time)=>(t as BusinessDay).month+'月'},
    localization:{timeFormatter:(t:Time)=>(t as BusinessDay).month+'月'}})
  const averages=Array.from({length:12},(_,i)=>years.reduce((sum,row)=>sum+row.values[i]!.cumulative,0)/years.length)
  const series=years.map((row,i)=>({values:row.values.map(v=>v.cumulative),color:colors[i]!,title:String(row.year)}))
  if(years.length>1)series.push({values:averages,color:getComputedStyle(el).color,title:'平均'})
  for(const {values,color,title} of series){
    const line=chart.addSeries(LineSeries,{title,color,lineWidth:title==='平均'?3:2,lastValueVisible:false,priceLineVisible:false,priceFormat:{type:'percent'}})
    line.setData(values.map((value,i)=>({time:{year:2000,month:i+1,day:1},value})))
  }
  chart.timeScale().fitContent()
  const theme=new MutationObserver(()=>{
    const color=getComputedStyle(el).color
    chart.applyOptions({layout:{textColor:color}})
    if(years.length>1)chart.panes()[0]?.getSeries().at(-1)?.applyOptions({color})
  })
  theme.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']})
  cleanup(()=>{theme.disconnect();chart.remove()})
},{flush:'post'})
</script>
<template>
  <div class="min-w-0 text-subtle">
    <div class="flex flex-wrap items-center justify-between gap-3 py-5">
      <span class="text-sm">月初开盘至月末收盘 · 年内累计表现</span>
      <ToggleGroupRoot type="single" aria-label="季节性年份" :model-value="limit" @update:model-value="v=>{if(v)limit=String(v)}">
        <ToggleGroupItem v-for="n in [1,5,10]" :key="n" :value="String(n)" class="rounded-lg border-0 bg-transparent px-3 py-2 font-sans text-sm text-subtle hover:bg-hovered data-[state=on]:bg-hovered data-[state=on]:text-ink">{{ n }}年</ToggleGroupItem>
      </ToggleGroupRoot>
    </div>
    <template v-if="visible.length">
      <div class="mb-4 flex flex-wrap gap-4 text-sm">
        <span v-for="(row,i) in visible" :key="row.year" class="flex items-center gap-1">
          <span class="size-2 rounded-full" :style="{backgroundColor:colors[i]}"/>{{ row.year }}
        </span>
        <span v-if="visible.length>1">平均</span>
      </div>
      <div ref="host" class="h-[280px] min-w-0 md:h-[360px]"/>
      <div v-if="!compact" class="mt-6 overflow-x-auto">
        <table class="w-full min-w-[840px] detail-data-table border-separate border-spacing-0 text-right text-sm">
          <caption class="pb-4 text-left font-semibold">各月涨跌幅</caption>
          <thead><tr><th>年份</th><th v-for="m in 12" :key="m">{{ m }}月</th></tr></thead>
          <tbody><tr v-for="row in visible" :key="row.year" class="[&>*]:border-0 [&>*]:border-b [&>*]:border-solid [&>*]:border-subtle/20">
            <th>{{ row.year }}</th>
            <td v-for="(point,m) in row.values" :key="m" class="py-4" :class="point.monthly>0?'text-fall':point.monthly<0?'text-rise':''">{{ percent(point.monthly) }}</td>
          </tr></tbody>
        </table>
      </div>
    </template>
    <p v-else role="status">{{ busy?'正在加载日线…':'暂无完整年度行情' }}</p>
  </div>
</template>
