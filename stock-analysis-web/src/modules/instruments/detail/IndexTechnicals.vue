<script setup lang="ts">
import { computed } from 'vue'
import type { StockBar } from '../../stocks/types'
import { stockNumber } from '../../stocks/stock-page-model'

// 按真实日线计算均线距离，不把单个指标当成综合评级。
const props=defineProps<{ daily:StockBar[]; busy:boolean }>()
const last=computed(()=>props.daily.at(-1))
const averages=computed(()=>[5,10,20,50,100,200].map(period=>{
  const rows=props.daily.slice(-period)
  const value=rows.length===period?rows.reduce((sum,row)=>sum+row.close,0)/period:null
  const distance=value&&last.value?(last.value.close/value-1)*100:null
  return {period,value,distance}
}))
const scale=computed(()=>Math.max(1,...averages.value.map(row=>Math.abs(row.distance??0))))
</script>
<template>
  <div v-if="last">
    <p class="py-4 text-sm">收盘价相对简单移动平均线的偏离 · {{ last.time }}</p>
    <div class="grid gap-x-14 md:grid-cols-2">
      <div v-for="row in averages" :key="row.period" class="grid grid-cols-[max-content_1fr_1fr] items-center gap-x-3 border-0 border-b border-solid border-subtle/20 py-4">
        <span>{{ row.period }} 日均线</span>
        <span class="text-right text-ink">{{ stockNumber(row.value) }}</span>
        <div class="text-right" :class="!row.distance?'':row.distance>0?'text-fall':'text-rise'">
          {{ row.distance==null?'—':(row.distance>0?'+':'')+stockNumber(row.distance)+'%' }}
          <div class="relative mt-1 h-1 rounded-full bg-hovered">
            <span v-if="row.distance" class="absolute h-full rounded-full bg-current" :class="row.distance>0?'left-1/2':'right-1/2'" :style="{width:Math.abs(row.distance)/scale*50+'%'}"/>
          </div>
        </div>
      </div>
    </div>
  </div>
  <p v-else role="status" class="pt-5">{{ busy?'正在加载日线…':'暂无可用日线' }}</p>
</template>
