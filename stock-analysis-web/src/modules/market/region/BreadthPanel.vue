<script setup lang="ts">
import { computed } from 'vue'
import { PopoverRoot, PopoverTrigger, PopoverPortal, PopoverContent, PopoverClose } from 'reka-ui'
import { CircleHelp, X } from '@lucide/vue'
import { number, compact, percent } from '../site/market-site-api'
import { snapshotLabel, type Breadth } from './api'
import { breadthGroups } from './breadth-model'
import BreadthGauge from './BreadthGauge.vue'

// 主视图聚焦四项广度，次级统计和计算口径可通过键盘、鼠标或触摸展开。
const props = defineProps<{ data: Breadth; indexName?: string }>()
const groups = computed(() => breadthGroups(props.data))
</script>
<template>
  <div class="breadth-panel">
    <div class="mt-2 flex flex-wrap items-center justify-between gap-2">
      <p class="text-sm text-subtle md:text-base">分析{{ indexName || (data.benchmark_symbol?.startsWith('HKEX') ? '香港股市' : '中国股市') }}波动背后的驱动力。</p>
      <PopoverRoot>
        <PopoverTrigger class="breadth-meta-pill inline-flex items-center gap-1.5 rounded-full px-3 py-1 font-sans text-xs font-medium text-ink tabular-nums" aria-label="查看市场广度统计口径">
          <span>{{ indexName ? data.session_date : snapshotLabel(data) }}</span>
          <span class="text-subtle">·</span>
          <span class="text-subtle">样本 {{ number(data.sample_size) }}/{{ number(data.universe_size) }}</span>
          <CircleHelp :size="14" class="text-subtle"/>
        </PopoverTrigger>
        <PopoverPortal>
          <PopoverContent align="end" :side-offset="8" :collision-padding="12"
            class="z-[6010] max-w-[min(380px,90vw)] rounded-xl bg-hovered p-4 font-sans text-sm leading-6 text-ink tabular-nums shadow-lg ring-1 ring-subtle/25">
            <PopoverClose class="float-right border-0 bg-transparent text-subtle" aria-label="关闭统计口径"><X :size="17"/></PopoverClose>
            <strong>市场广度统计口径</strong>
            <div>下跌组含平盘，涨跌家数净额 {{ number(data.metrics.net_advances) }}，涨跌比 {{ number(data.metrics.ad_ratio) }}。</div>
            <div>上涨 / 下跌成交量（股） {{ compact(data.metrics.up_volume) }} / {{ compact(data.metrics.down_volume) }}</div>
            <div>新高和新低的占比以两类事件总数为分母。均线与指数按各周期有效样本统计。</div>
            <div>等权股票相对{{ data.benchmark_name }}，近一个月收益差 {{ percent(data.metrics.equal_weight_vs_benchmark_spread_21d) }}</div>
            <div v-for="row in data.chart" :key="row.label">{{ row.label }} · {{ number(row.eligible) }} 只 · 净高点 {{ percent(row.highLowPercent) }}</div>
          </PopoverContent>
        </PopoverPortal>
      </PopoverRoot>
    </div>
    <div class="breadth-grid mt-4">
      <BreadthGauge v-for="group in groups" :key="group.title" v-bind="group" :data="data"/>
    </div>
  </div>
</template>
<style scoped>
.breadth-panel {
  container-type: inline-size;
}
.breadth-meta-pill {
  border: 1px solid color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 12%, transparent);
  background: color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 4%, transparent);
}
.breadth-meta-pill:hover {
  border-color: color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 24%, transparent);
}
.breadth-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
}
@container (min-width: 640px) {
  .breadth-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 20px;
  }
}
</style>
