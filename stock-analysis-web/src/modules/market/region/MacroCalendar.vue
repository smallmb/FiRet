<script setup lang="ts">
import { computed } from 'vue'
import { number, type MacroSeries } from '../site/market-site-api'
import { recentReleases, indicatorPath } from './macro-model'
import MarketRail from './MarketRail.vue'
import SectionLink from '../../../components/ui/SectionLink.vue'

// 每张卡展示同一指标相邻两次真实公布值，缺失前值时保留空态。
const props = defineProps<{ rows: MacroSeries[] }>()
const events = computed(() => recentReleases(props.rows))
</script>
<template>
  <section class="min-w-0">
    <div class="flex items-center gap-4">
      <SectionLink small title="财经日历"/>
      <span class="text-sm">已公布</span>
    </div>
    <MarketRail v-if="events.length" label="财经日历">
      <RouterLink v-for="{row,point,previous} in events" :key="row.code + point.period_end" :to="indicatorPath(row.code)"
        class="flex w-60 shrink-0 flex-col gap-4 rounded-2xl border border-solid border-subtle/25 p-4 hover:bg-hovered md:w-[calc((100cqw-64px)/3)] xl:w-[calc((100cqw-96px)/4)] min-[100rem]:w-[calc((100cqw-128px)/5)]">
        <time :datetime="point.period_end" class="text-sm">{{ point.period_end }}</time>
        <span class="flex items-center gap-2 font-semibold text-ink"><img src="/assets/7303ab24661c5848-CN.svg" class="size-6 rounded-full object-cover" alt="中国"/>{{ row.name }}</span>
        <span class="grid grid-cols-2 text-sm">公布值<span>前值</span>
          <strong class="text-base font-medium text-ink">{{ number(point.value) }}{{ row.unit }}</strong>
          <strong class="text-base font-medium text-ink">{{ previous ? number(previous.value) + row.unit : '—' }}</strong>
        </span>
      </RouterLink>
    </MarketRail>
    <p v-else role="status" class="py-6 text-sm">暂无已公布的财经事件</p>
  </section>
</template>
