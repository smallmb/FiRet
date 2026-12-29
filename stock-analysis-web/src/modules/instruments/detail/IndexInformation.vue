<script setup lang="ts">
import { computed, ref } from 'vue'
import { ToggleGroupRoot, ToggleGroupItem } from 'reka-ui'
import DetailFacts from './DetailFacts.vue'
import SectionLink from '../../../components/ui/SectionLink.vue'
import { stockNumber } from '../../stocks/stock-page-model'
import type { StockBar } from '../../stocks/types'

const props = defineProps<{ symbol: string; exchange: string; daily: StockBar[] }>()
const recent = computed(() => props.daily.at(-1))
const periods = [20, 60, 250]
const period = ref(20)
// 窗口按交易记录计数，缺少高低价的日线不以收盘价填充。
const range = computed(() => {
  const rows = props.daily.slice(-period.value)
  if (rows.length !== period.value || rows.some(r => !Number.isFinite(r.low) || !Number.isFinite(r.high))) return
  const low = Math.min(...rows.map(r => r.low!))
  const high = Math.max(...rows.map(r => r.high!))
  const close = rows.at(-1)!.close
  if (close < low || close > high) return
  return { low, high, close, start: rows[0]!.time, position: high === low ? 50 : (close-low)/(high-low)*100 }
})
</script>
<template>
  <section v-if="recent">
    <SectionLink small title="指数信息"/>
    <p class="mt-3 text-sm">{{ exchange }} · {{ symbol }} · 日线截至 {{ recent.time }}</p>
    <DetailFacts :rows="[['开盘',stockNumber(recent.open)],['最高',stockNumber(recent.high)],['最低',stockNumber(recent.low)],['收盘',stockNumber(recent.close)]]"/>
    <div class="mt-8 flex flex-wrap items-center justify-between gap-3">
      <span class="font-medium text-ink">交易区间</span>
      <ToggleGroupRoot type="single" aria-label="交易区间" :model-value="String(period)" @update:model-value="v=>{if(v)period=Number(v)}">
        <ToggleGroupItem v-for="n in periods" :key="n" :value="String(n)"
          class="rounded-lg border-0 bg-transparent px-3 py-2 font-sans text-sm text-subtle hover:bg-hovered data-[state=on]:bg-hovered data-[state=on]:text-ink">{{ n }} 日</ToggleGroupItem>
      </ToggleGroupRoot>
    </div>
    <div v-if="range" class="mt-4">
      <div class="relative h-1 rounded-full bg-subtle/30">
        <div class="absolute h-1 rounded-full bg-focus" :style="{width:range.position+'%'}"/>
        <span class="absolute -top-1 size-3 -translate-x-1/2 rounded-full bg-focus" :style="{left:range.position+'%'}"/>
      </div>
      <div class="mt-3 flex justify-between gap-2 text-sm">
        <span>{{ stockNumber(range.low) }}</span>
        <span class="text-ink">收盘 {{ stockNumber(range.close) }}</span>
        <span>{{ stockNumber(range.high) }}</span>
      </div>
      <p class="mt-2 text-sm">{{ range.start }} 至 {{ recent.time }}</p>
    </div>
    <p v-else class="mt-4 text-sm">该区间缺少完整的日线高低价</p>
  </section>
</template>
