<script setup lang="ts">

import StockAvatar from './StockAvatar.vue'
import type { RegionQuote } from './api'

// 统一处理缺图、缺报价和交易状态，不从闭市时长猜测行情延迟。
defineProps<{ row: Pick<RegionQuote,'symbol'|'name'|'market_status'|'quote_age_seconds'> & { logo_url?: string | null }; trend?: boolean; delayed?: boolean }>()
const states = { open: '开市', closed: '休市', break: '午间休市' }
</script>
<template>
  <span class="flex min-w-0 items-center gap-2">
    <StockAvatar :symbol="row.symbol" :name="row.name" :src="row.logo_url" class="grid size-9 place-items-center bg-hovered text-base font-semibold text-subtle"/>
    <span class="flex min-w-0 flex-col items-start gap-0.5">
      <span class="flex w-full min-w-0 items-center gap-1 text-base font-medium text-ink">
        <span class="truncate">{{ trend ? row.symbol.split(':')[1] : row.name }}</span>
        <sup v-if="delayed || (row.quote_age_seconds ?? 0) > 0" class="self-start text-[10px] font-semibold text-lag">D</sup>
        <span :data-cursor-hint="states[row.market_status]" :aria-description="states[row.market_status]" v-if="row.market_status" role="img" :aria-label="states[row.market_status]"
          class="ml-1 shrink-0 rounded-full" :class="row.market_status === 'open' ? 'size-2 bg-[#089981]' : 'h-1 w-2.5 bg-subtle/70'"/>
      </span>
      <span v-if="trend" class="max-w-full truncate text-sm text-subtle">{{ row.name }}</span>
      <span v-else class="shrink-0 whitespace-nowrap rounded-md bg-hovered px-2 text-xs leading-6 font-medium text-subtle tabular-nums transition-colors group-hover:bg-selection group-hover:text-white group-focus-visible:bg-selection group-focus-visible:text-white group-data-[state=open]:bg-selection group-data-[state=open]:text-white">{{ row.symbol.split(':')[1] }}</span>
    </span>
  </span>
</template>
