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
  <div class="region-stocks mt-5 grid min-w-0 grid-cols-1 gap-10 md:gap-14 max-md:[&_h3]:text-2xl">
    <section class="min-w-0">
      <SectionLink small title="社区趋势"/>
      <QueryBlock :query="store.trends" :market="market" empty-text="暂无社区趋势">
        <template #default="{ data }">
          <CommunityTrends :rows="data"/>
        </template>
        <template #loading>
          <div class="mt-5 flex gap-4 overflow-hidden" role="status" aria-label="正在加载社区趋势">
            <div v-for="n in 4" :key="n" class="region-skeleton-card h-[148px] w-60 shrink-0 p-4">
              <div class="flex items-center gap-2.5">
                <div class="region-skel size-9 rounded-full"/>
                <div class="flex-1 space-y-2">
                  <div class="region-skel h-3.5 w-20 rounded"/>
                  <div class="region-skel h-3 w-28 rounded"/>
                </div>
              </div>
              <div class="mt-8 space-y-2">
                <div class="region-skel h-4 w-24 rounded"/>
                <div class="region-skel h-3.5 w-16 rounded"/>
              </div>
            </div>
          </div>
        </template>
      </QueryBlock>
    </section>
    <section class="min-w-0">
      <SectionLink small title="市场广度"/>
      <QueryBlock :query="store.breadth" :market="market" :is-empty="data => data.sample_size === 0"
        empty-text="暂无市场广度数据">
        <template #default="{ data }">
          <BreadthPanel :data="data"/>
        </template>
        <template #loading>
          <div class="breadth-skeleton-wrap mt-4" role="status" aria-label="正在加载市场广度">
            <div class="breadth-skeleton-grid">
              <div v-for="n in 4" :key="n" class="region-skeleton-card p-5">
                <div class="flex items-center justify-between gap-2">
                  <div class="region-skel h-5 w-32 rounded"/>
                  <div class="region-skel h-6 w-20 rounded-lg"/>
                </div>
                <div class="mx-auto mt-4 aspect-[44/23] w-full max-w-[300px] flex items-end justify-center">
                  <div class="region-skel h-[88%] w-[88%] rounded-t-full"/>
                </div>
                <div class="mt-4 flex justify-center gap-4">
                  <div class="region-skel h-3.5 w-24 rounded"/>
                  <div class="region-skel h-3.5 w-24 rounded"/>
                </div>
              </div>
            </div>
          </div>
        </template>
      </QueryBlock>
      <RouterLink :to="{ path: '/stocks/movers', query: market === 'HKEX' ? {market} : {} }"
        class="mt-6 inline-flex items-center font-medium hover:opacity-75">
        <span class="inline-flex items-center text-focus">查看全部{{ market === 'CN' ? '中国' : '香港' }}股票<ChevronRight :size="16"/></span>
      </RouterLink>
    </section>
    <QueryBlock :query="store.movers" :market="market" empty-text="暂无股票榜单">
      <template #default="{ data }">
        <StockRankings :market="market" :data="data" :refreshing="store.movers.busy" @refresh="store.movers.refresh(market)"/>
      </template>
      <template #loading>
        <div class="rankings-skeleton-wrap" role="status" aria-label="正在加载股票榜单">
          <div class="mb-4 flex gap-2">
            <div class="region-skel h-7 w-44 rounded-full"/>
            <div class="region-skel h-7 w-32 rounded-full"/>
          </div>
          <div class="rankings-skeleton-grid">
            <div v-for="card in 4" :key="card" class="min-w-0">
              <div class="region-skel mb-5 h-6 w-36 rounded"/>
              <div v-for="row in 6" :key="row" class="flex h-[77px] items-center justify-between gap-3 border-0 border-t border-solid border-subtle/15 first:border-t-0">
                <div class="flex items-center gap-2.5">
                  <div class="region-skel size-9 rounded-full"/>
                  <div class="space-y-2">
                    <div class="region-skel h-4 w-24 rounded"/>
                    <div class="region-skel h-5 w-14 rounded-md"/>
                  </div>
                </div>
                <div class="flex flex-col items-end gap-1.5">
                  <div class="region-skel h-4 w-16 rounded"/>
                  <div class="region-skel h-3.5 w-12 rounded"/>
                </div>
              </div>
            </div>
          </div>
        </div>
      </template>
    </QueryBlock>
    <div class="region-calendars-wrap">
      <div class="region-calendars-grid">
        <section class="min-w-0">
          <SectionLink small title="财报日历"/>
          <QueryBlock :query="store.calendar" :market="market" empty-text="暂无财报披露记录">
            <template #default="{ data }">
              <StockCalendar :rows="data" reports/>
            </template>
            <template #loading>
              <div class="mt-6 space-y-2" role="status" aria-label="正在加载财报日历">
                <div v-for="n in 3" :key="n" class="flex min-h-20 items-center gap-3 border-0 border-b border-solid border-subtle/15 py-3">
                  <div class="region-skel h-10 w-14 rounded-md"/>
                  <div class="region-skel size-9 rounded-full"/>
                  <div class="flex-1 space-y-2">
                    <div class="region-skel h-4 w-28 rounded"/>
                    <div class="region-skel h-4 w-16 rounded"/>
                  </div>
                  <div class="region-skel h-4 w-16 rounded"/>
                </div>
              </div>
            </template>
          </QueryBlock>
        </section>
        <section class="min-w-0">
          <SectionLink small title="上市日历"/>
          <QueryBlock :query="store.listings" :market="market" empty-text="暂无上市记录">
            <template #default="{ data }">
              <StockCalendar :rows="data"/>
            </template>
            <template #loading>
              <div class="mt-6 space-y-2" role="status" aria-label="正在加载上市日历">
                <div v-for="n in 3" :key="n" class="flex min-h-20 items-center gap-3 border-0 border-b border-solid border-subtle/15 py-3">
                  <div class="region-skel h-10 w-14 rounded-md"/>
                  <div class="region-skel size-9 rounded-full"/>
                  <div class="flex-1 space-y-2">
                    <div class="region-skel h-4 w-28 rounded"/>
                    <div class="region-skel h-4 w-16 rounded"/>
                  </div>
                  <div class="region-skel h-4 w-12 rounded"/>
                </div>
              </div>
            </template>
          </QueryBlock>
        </section>
      </div>
    </div>
  </div>
</template>
<style scoped>
/* 股票区继承全局红涨绿跌/绿涨红跌变量，不被局部硬编码覆写。 */
.region-stocks {
  --region-rise: var(--color-up, #f23645);
  --region-fall: var(--color-down, #089981);
}
.breadth-skeleton-wrap,
.rankings-skeleton-wrap,
.region-calendars-wrap {
  container-type: inline-size;
}
.breadth-skeleton-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
}
.rankings-skeleton-grid,
.region-calendars-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 44px;
}
@container (min-width: 640px) {
  .breadth-skeleton-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 20px;
  }
}
@container (min-width: 860px) {
  .rankings-skeleton-grid,
  .region-calendars-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    column-gap: 56px;
    row-gap: 56px;
  }
}
.region-skeleton-card {
  border: 1px solid color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 10%, transparent);
  background: color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 3%, transparent);
  border-radius: 16px;
}
.region-skel {
  background: linear-gradient(90deg, var(--skel-base, rgb(120 123 134 / 0.14)) 25%, var(--skel-shine, rgb(120 123 134 / 0.24)) 50%, var(--skel-base, rgb(120 123 134 / 0.14)) 75%);
  background-size: 220% 100%;
  animation: firet-shimmer 1.45s ease-in-out infinite;
}
@media (prefers-reduced-motion: reduce) {
  .region-skel {
    animation: none;
    background: var(--skel-base, rgb(120 123 134 / 0.14));
  }
}
</style>
