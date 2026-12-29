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
  <div class="mt-2 flex flex-wrap items-center justify-between gap-2">
    <p class="text-base md:text-lg">分析{{ indexName || (data.benchmark_symbol?.startsWith('HKEX') ? '香港股市' : '中国股市') }}波动背后的驱动力。</p>
    <PopoverRoot>
      <PopoverTrigger class="inline-flex items-center gap-1 border-0 bg-transparent p-0 font-sans text-xs text-subtle hover:text-ink" aria-label="查看市场广度统计口径">
        {{ indexName ? data.session_date : snapshotLabel(data) }} · 样本 {{ number(data.sample_size) }}/{{ number(data.universe_size) }} <CircleHelp :size="16"/>
      </PopoverTrigger>
      <PopoverPortal>
        <PopoverContent align="end" :side-offset="8" :collision-padding="12"
          class="z-[6010] max-w-[min(380px,90vw)] rounded-xl bg-hovered p-4 font-sans text-sm leading-6 text-ink shadow-lg ring-1 ring-subtle/25">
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
  <div class="mt-6 grid grid-cols-1 gap-y-12 md:grid-cols-2 md:gap-x-12 md:gap-y-16">
    <BreadthGauge v-for="group in groups" :key="group.title" v-bind="group" :data="data"/>
  </div>
</template>
