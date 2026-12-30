<script setup lang="ts">
import { Info } from '@lucide/vue'
import { Primitive } from 'reka-ui'
import EpsEstimates from './EpsEstimates.vue'
import MonthlyRatings from './MonthlyRatings.vue'
import SectionLink from '../../components/ui/SectionLink.vue'
import RatingGauge from '../../components/ui/RatingGauge.vue'
import SkeletonBlock from '../../components/ui/SkeletonBlock.vue'
import { useStockResearch } from './useStockResearch'

const props = defineProps<{ symbol: string; compact?: boolean }>()
const { result, busy, error, load } = useStockResearch(() => props.symbol, 'analyst-ratings')
const ratingHint = '基于最近一期分析师五档评级样本加权综合视图，点击标题可查看各月明细分布。'
</script>

<template>
  <section class="stock-forecast min-w-0 text-subtle" :class="{ 'is-compact-card': compact }" :aria-busy="busy">
    <template v-if="!compact">
      <h2 class="mb-6 text-2xl font-semibold md:text-[28px]">预测</h2>
      <EpsEstimates v-if="!symbol.startsWith('HKEX:')" :symbol="symbol" />
    </template>
    <div class="forecast-head">
      <SectionLink small title="分析师评级" :to="compact ? `/symbols/${symbol.replace(':', '-')}/forecast-price-target/` : undefined" />
      <p class="forecast-subtitle">
        <span>专业评级的综合视图。</span>
        <span
          :data-cursor-hint="ratingHint"
          :aria-description="ratingHint"
          tabindex="0"
          class="forecast-info"
          aria-label="分析师评级说明"
        >
          <Info :size="15" />
        </span>
      </p>
    </div>

    <div v-if="busy" class="mt-6 flex flex-col items-center gap-4 py-4" role="status" aria-label="正在查询分析师评级">
      <SkeletonBlock width="220px" height="112px" radius="120px 120px 12px 12px" />
      <SkeletonBlock width="72px" height="22px" radius="6px" />
      <div class="mt-2 flex gap-6">
        <SkeletonBlock width="48px" height="36px" radius="6px" />
        <SkeletonBlock width="48px" height="36px" radius="6px" />
        <SkeletonBlock width="48px" height="36px" radius="6px" />
      </div>
    </div>

    <p v-else-if="error" class="pt-5" role="alert">
      评级来源暂不可用
      <Primitive as="button" class="border-0 bg-transparent text-focus" @click="load">重试</Primitive>
    </p>

    <!-- 仅展示校验通过的月度分布，不把旧版接口的研报条目作为评级。 -->
    <MonthlyRatings
      v-else-if="result?.method === 'monthly' && result.months?.length"
      :key="symbol"
      :months="result.months"
      :source="result.source_url"
      :compact="compact"
    />

    <div v-else-if="compact" class="flex flex-col items-center text-center">
      <RatingGauge :score="null" caption="暂无评级" variant="analyst" size="lg" />
      <p class="mt-4 text-xs text-subtle">
        {{ result?.status === 'unsupported' ? '暂无该市场的评级来源' : '暂无可核实的月度分析师评级' }}
      </p>
    </div>

    <p v-else class="pt-6 text-sm text-subtle">
      {{ result?.status === 'unsupported' ? '暂无该市场的评级来源' : '暂无可核实的月度分析师评级' }}
    </p>
  </section>
</template>

<style scoped>
.stock-forecast.is-compact-card {
  padding: 22px 24px 24px;
  border-radius: 16px;
  border: 1px solid color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 10%, transparent);
  background: color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 2%, transparent);
}
.forecast-head {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 20px;
}
.forecast-subtitle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  font-size: 13px;
  line-height: 18px;
  color: var(--color-text-secondary, var(--region-muted, #787b86));
}
.forecast-info {
  display: inline-flex;
  align-items: center;
  color: var(--color-text-secondary, var(--region-muted, #787b86));
  cursor: help;
}
.forecast-info:hover {
  color: var(--color-text-primary, var(--region-ink, #f2f2f2));
}
</style>
