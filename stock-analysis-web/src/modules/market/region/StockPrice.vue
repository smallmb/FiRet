<script setup lang="ts">
import { percent } from '../site/market-site-api'
import type { RegionQuote } from './api'

// 行情统一保留两位小数，港币报价允许第三位有效小数。
defineProps<{ row: RegionQuote; badge?: boolean; inline?: boolean }>()
const price = (value: number | null) => value == null || !Number.isFinite(value) ? '—'
  : value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 3 })
</script>
<template>
  <span class="flex shrink-0 gap-1 text-base font-medium whitespace-nowrap" :class="badge ? 'w-[47%] sm:w-[36%] lg:w-[42%] xl:w-[36%] flex-row items-center justify-between max-[23rem]:flex-col max-[23rem]:items-end' : inline ? 'flex-row items-center gap-x-3' : 'flex-col'">
    <span class="text-ink">{{ price(row.price) }}<small class="ml-0.5 text-[11px] font-normal text-subtle">{{ row.currency }}</small></span>
    <span :class="[
      badge ? 'min-w-16 rounded-lg px-1.5 py-1 text-center text-sm leading-6 font-semibold' : '',
      !row.change_percent ? 'text-subtle' : row.change_percent > 0
        ? (badge ? 'bg-rise text-white' : 'text-rise') : (badge ? 'bg-fall text-white' : 'text-fall'),
    ]">{{ percent(row.change_percent) }}</span>
  </span>
</template>
