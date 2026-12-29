<script setup lang="ts">
import { stockPath } from '../site/market-site-api'
import type { RegionQuote } from './api'
import StockIdentity from './StockIdentity.vue'
import StockPrice from './StockPrice.vue'
import MarketRail from './MarketRail.vue'

// 趋势卡保留行情与名单各自的时间。
defineProps<{ rows: RegionQuote[] }>()
</script>
<template>
  <MarketRail label="社区趋势">
    <RouterLink v-for="row in rows" :key="row.symbol" :to="stockPath(row.symbol)"

      class="flex h-[148px] w-60 shrink-0 flex-col justify-between rounded-2xl border border-solid border-subtle/25 p-4 hover:bg-hovered focus-visible:-outline-offset-2 md:w-[calc((100cqw-64px)/3)] lg:w-[calc((100cqw-96px)/4)] min-[90rem]:w-[calc((100cqw-128px)/5)] min-[120rem]:w-[calc((100cqw-160px)/6)]">
      <StockIdentity :row="row" trend/>
      <StockPrice :row="row"/>
    </RouterLink>
  </MarketRail>
</template>
