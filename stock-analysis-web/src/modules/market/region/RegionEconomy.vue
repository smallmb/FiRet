<script setup lang="ts">
import { nextTick, ref } from 'vue'
import MarketMacroSummary from '../site/MarketMacroSummary.vue'
import SectionLink from '../../../components/ui/SectionLink.vue'
import SkeletonBlock from '../../../components/ui/SkeletonBlock.vue'
import MacroTable from './MacroTable.vue'
import MacroCalendar from './MacroCalendar.vue'
import QueryBlock from './QueryBlock.vue'
import { groups } from './macro-model'
import type { useRegion } from './useRegion'
import type { Region } from './api'

defineProps<{ market: Region; query: ReturnType<typeof useRegion>['macro'] }>()
const code = ref('gdp_annual')
const summary = ref<HTMLElement>()
// 选择表格中的指标后定位到对应的图表和选中项，键盘操作也保留焦点。
async function select(value: string) {
  code.value = value
  await nextTick()
  const active = summary.value?.querySelector<HTMLElement>('[aria-pressed="true"]')
  active?.focus({ preventScroll: true })
  active?.scrollIntoView({ block:'nearest', inline:'center', behavior:'instant' })
  summary.value?.scrollIntoView({ block:'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
}
</script>
<template>
  <QueryBlock :query="query" :market="market" :is-empty="rows => !rows.some(row => row.points.length)"
    empty-text="暂无经济指标数据">
    <template #default="{ data }">
      <div class="mt-6 grid min-w-0 grid-cols-1 gap-14 text-subtle md:gap-20 max-md:[&_h3]:text-2xl">
        <section ref="summary" class="min-w-0">
          <SectionLink small title="主要经济指标"/>
          <MarketMacroSummary :rows="data" v-model="code"/>
        </section>
        <div class="grid min-w-0 grid-cols-1 gap-12 lg:grid-cols-2 xl:gap-16">
          <MacroTable v-for="[title,category,codes] in groups" :key="category" :title="title" :category="category"
            :codes="codes" :rows="data" @select="select"/>
        </div>
        <MacroCalendar :rows="data"/>
      </div>
    </template>
    <template #loading>
      <div class="mt-6 grid min-w-0 grid-cols-1 gap-12" role="status" aria-label="正在加载经济指标">
        <div class="space-y-4">
          <SkeletonBlock width="140px" height="22px" />
          <div class="flex gap-3 overflow-hidden">
            <div v-for="n in 5" :key="n" class="w-48 shrink-0 rounded-2xl border border-solid border-subtle/15 p-4 space-y-2.5">
              <SkeletonBlock width="96px" height="14px" />
              <SkeletonBlock width="72px" height="20px" />
              <SkeletonBlock width="56px" height="12px" />
            </div>
          </div>
          <SkeletonBlock width="100%" height="220px" radius="14px" />
        </div>
        <div class="grid min-w-0 grid-cols-1 gap-10 lg:grid-cols-2">
          <div v-for="group in 2" :key="group" class="space-y-3">
            <SkeletonBlock width="112px" height="20px" />
            <div v-for="row in 4" :key="row" class="flex items-center justify-between border-0 border-b border-solid border-subtle/15 py-3">
              <SkeletonBlock width="140px" height="14px" />
              <SkeletonBlock width="72px" height="14px" />
            </div>
          </div>
        </div>
      </div>
    </template>
  </QueryBlock>
</template>
