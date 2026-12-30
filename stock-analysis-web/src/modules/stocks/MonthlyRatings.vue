<script setup lang="ts">
import { computed, ref } from 'vue'
import { ToggleGroupItem, ToggleGroupRoot } from 'reka-ui'
import type { RatingMonth } from './useStockResearch'

const props = defineProps<{months: RatingMonth[]; source?: string}>()
const period = ref('')
// 月度统计来自相同样本窗口，避免叠加跨月重复评级。
const current = computed(() => props.months.find(row => row.month === period.value) ?? props.months[0]!)
const groups = computed(() => Object.entries(current.value.counts))
const colors: Record<string,string> = {
  强烈买入:'bg-rise',买入:'bg-rise/60',持有:'bg-subtle',卖出:'bg-fall/60',强烈卖出:'bg-fall'
}
</script>
<template>
  <div class="mt-4">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <a :href="source" target="_blank" rel="noopener noreferrer" class="text-sm hover:text-focus">Stock Analysis ↗</a>
      <span class="text-sm">{{ current.month }} · {{ current.total }} 份评级</span>
    </div>
    <!-- 保留来源的五档分布，不把数量最多的一档解释成综合结论。 -->
    <div class="mt-5 space-y-4" aria-live="polite">
      <div v-for="[label,count] in groups" :key="label" class="grid grid-cols-[5rem_1fr_2rem] items-center gap-3">
        <span>{{ label }}</span>
        <div class="h-2.5 rounded-full bg-hovered">
          <div class="h-full rounded-full transition-[width] motion-reduce:transition-none" :class="colors[label]" :style="{width:100*count/current.total+'%'}"/>
        </div>
        <span class="text-right font-medium text-ink tabular-nums">{{ count }}</span>
      </div>
    </div>
    <ToggleGroupRoot type="single" aria-label="评级月份" class="mt-6 flex flex-wrap gap-1"
      :model-value="current.month" @update:model-value="v=>{if(v)period=String(v)}">
      <ToggleGroupItem v-for="row in months.slice().reverse()" :key="row.month" :value="row.month" :aria-label="row.month"
        class="rounded-lg border-0 bg-transparent px-2 py-2 font-sans text-sm text-subtle hover:bg-hovered data-[state=on]:bg-hovered data-[state=on]:text-ink">
        {{ row.month }}
      </ToggleGroupItem>
    </ToggleGroupRoot>
  </div>
</template>
