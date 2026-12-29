<script setup lang="ts">
import { ChevronRight } from '@lucide/vue'
import SectionLink from '../../../components/ui/SectionLink.vue'
import type { Region } from './api'
import type { useRegion } from './useRegion'
import QueryBlock from './QueryBlock.vue'
import CommunityTrends from './CommunityTrends.vue'
import BreadthPanel from './BreadthPanel.vue'
import StockRankings from './StockRankings.vue'
import StockCalendar from './StockCalendar.vue'

// 股票区只负责组合业务组件，各请求独立展示加载、失败、空结果与重试状态。
defineProps<{ market: Region; store: ReturnType<typeof useRegion> }>()
</script>
<template>
  <div class="mt-6 grid min-w-0 grid-cols-1 gap-14 md:gap-20 max-md:[&_h3]:text-2xl">
    <section class="min-w-0">
      <SectionLink small title="社区趋势"/>
      <QueryBlock :query="store.trends" :market="market" v-slot="{data}">
        <CommunityTrends :rows="data"/>
      </QueryBlock>
    </section>
    <section>
      <SectionLink small title="市场广度"/>
      <QueryBlock :query="store.breadth" :market="market" v-slot="{data}">
        <BreadthPanel :data="data"/>
      </QueryBlock>
      <RouterLink :to="{ path: '/markets/stocks-china/market-movers-all-stocks/', query: market === 'HKEX' ? {market} : {} }"
        class="mt-10 inline-flex items-center font-medium hover:opacity-75">
        <span class="inline-flex items-center text-focus">查看全部{{ market === 'CN' ? '中国' : '香港' }}股票<ChevronRight :size="16"/></span>
      </RouterLink>
    </section>
    <QueryBlock :query="store.movers" :market="market" v-slot="{data}">
      <StockRankings :market="market" :data="data" :refreshing="store.movers.busy" @refresh="store.movers.refresh(market)"/>
    </QueryBlock>
    <div class="grid min-w-0 grid-cols-1 gap-14 lg:grid-cols-2 lg:gap-16">
      <section class="min-w-0">
        <SectionLink small title="财报日历"/>
        <QueryBlock :query="store.calendar" :market="market" v-slot="{data}">
          <StockCalendar :rows="data" reports/>
        </QueryBlock>
      </section>
      <section class="min-w-0">
        <SectionLink small title="上市日历"/>
        <QueryBlock :query="store.listings" :market="market" v-slot="{data}">
          <StockCalendar :rows="data"/>
        </QueryBlock>
      </section>
    </div>
  </div>
</template>
