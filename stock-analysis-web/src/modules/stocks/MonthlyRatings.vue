<script setup lang="ts">
import { computed, ref } from 'vue'
import { ToggleGroupItem, ToggleGroupRoot } from 'reka-ui'
import RatingGauge from '../../components/ui/RatingGauge.vue'
import type { RatingMonth } from './useStockResearch'

const props = defineProps<{ months: RatingMonth[]; source?: string; compact?: boolean }>()
const period = ref('')
// 月度统计来自相同样本窗口，避免叠加跨月重复评级。
const current = computed(() => props.months.find(row => row.month === period.value) ?? props.months[0]!)
const groups = computed(() => Object.entries(current.value.counts))
const colors: Record<string, string> = {
  强烈买入: 'bg-rise',
  买入: 'bg-rise/60',
  持有: 'bg-subtle',
  卖出: 'bg-fall/60',
  强烈卖出: 'bg-fall',
}

const weights: Record<string, number> = {
  强烈买入: 1,
  买入: 0.5,
  持有: 0,
  卖出: -0.5,
  强烈卖出: -1,
}

const consensusScore = computed<number | null>(() => {
  const total = current.value.total
  if (!total) return null
  let sum = 0
  for (const [label, count] of Object.entries(current.value.counts)) {
    sum += (weights[label] ?? 0) * count
  }
  return sum / total
})

const consensusCaption = computed(() => {
  const s = consensusScore.value
  if (s == null) return '—'
  if (s < -0.5) return '强烈卖出'
  if (s < -0.1) return '卖出'
  if (s <= 0.1) return '持有'
  if (s <= 0.5) return '买入'
  return '强烈买入'
})

const summaryCounts = computed(() => {
  const c = current.value.counts
  const sell = (c['强烈卖出'] ?? 0) + (c['卖出'] ?? 0)
  const hold = c['持有'] ?? 0
  const buy = (c['买入'] ?? 0) + (c['强烈买入'] ?? 0)
  return [
    { label: '卖出', value: sell, tone: 'sell' },
    { label: '持有', value: hold, tone: 'hold' },
    { label: '买入', value: buy, tone: 'buy' },
  ]
})
</script>

<template>
  <div v-if="compact" class="monthly-compact">
    <RatingGauge
      :score="consensusScore"
      :caption="consensusCaption"
      variant="analyst"
      size="lg"
    />
    <div class="analyst-counts">
      <span v-for="item in summaryCounts" :key="item.label">
        <b :class="item.tone === 'buy' ? 'count-buy' : item.tone === 'sell' ? 'count-sell' : ''">{{ item.value }}</b>
        {{ item.label }}
      </span>
    </div>
    <div class="mt-4 flex flex-wrap items-center justify-center gap-3 text-xs text-subtle">
      <span>{{ current.month }} · {{ current.total }} 份评级</span>
      <a v-if="source" :href="source" target="_blank" rel="noopener noreferrer" class="hover:text-focus">Stock Analysis ↗</a>
    </div>
  </div>

  <div v-else class="mt-4 grid gap-8 lg:grid-cols-[280px_minmax(0,1fr)] lg:items-center">
    <div class="flex flex-col items-center">
      <RatingGauge
        :score="consensusScore"
        :caption="consensusCaption"
        variant="analyst"
        size="lg"
      />
      <span class="mt-3 text-xs text-subtle">{{ current.month }} · {{ current.total }} 份样本</span>
    </div>
    <div>
      <div class="flex flex-wrap items-center justify-between gap-2">
        <a v-if="source" :href="source" target="_blank" rel="noopener noreferrer" class="text-sm hover:text-focus">Stock Analysis ↗</a>
        <span class="text-sm">{{ current.month }} · {{ current.total }} 份评级</span>
      </div>
      <!-- 保留来源的五档分布，不把数量最多的一档解释成综合结论。 -->
      <div class="mt-5 space-y-4" aria-live="polite">
        <div v-for="[label, count] in groups" :key="label" class="grid grid-cols-[5rem_1fr_2rem] items-center gap-3">
          <span>{{ label }}</span>
          <div class="h-2.5 rounded-full bg-hovered">
            <div
              class="h-full rounded-full transition-[width] motion-reduce:transition-none"
              :class="colors[label]"
              :style="{ width: 100 * count / current.total + '%' }"
            />
          </div>
          <span class="text-right font-medium text-ink tabular-nums">{{ count }}</span>
        </div>
      </div>
      <ToggleGroupRoot
        type="single"
        aria-label="评级月份"
        class="mt-6 flex flex-wrap gap-1"
        :model-value="current.month"
        @update:model-value="v => { if (v) period = String(v) }"
      >
        <ToggleGroupItem
          v-for="row in months.slice().reverse()"
          :key="row.month"
          :value="row.month"
          :aria-label="row.month"
          class="rounded-lg border-0 bg-transparent px-2 py-2 font-sans text-sm text-subtle hover:bg-hovered data-[state=on]:bg-hovered data-[state=on]:text-ink"
        >
          {{ row.month }}
        </ToggleGroupItem>
      </ToggleGroupRoot>
    </div>
  </div>
</template>

<style scoped>
.monthly-compact {
  text-align: center;
}
.analyst-counts {
  display: flex;
  justify-content: center;
  gap: 28px;
  margin-top: 20px;
  color: var(--color-text-secondary, var(--region-muted, #787b86));
  font-size: 13px;
  line-height: 18px;
}
.analyst-counts b {
  display: block;
  color: var(--color-text-primary, var(--region-ink, #f2f2f2));
  font-size: 18px;
  line-height: 24px;
  font-weight: 600;
  margin-bottom: 4px;
  font-variant-numeric: tabular-nums;
}
.analyst-counts b.count-buy {
  color: #089981;
}
.analyst-counts b.count-sell {
  color: #ff9800;
}
</style>
