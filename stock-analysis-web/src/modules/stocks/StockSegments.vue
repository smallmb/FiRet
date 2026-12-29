<script setup lang="ts">
import { computed, ref } from 'vue'
import { Primitive, ToggleGroupItem, ToggleGroupRoot } from 'reka-ui'
import { stockAmount } from './stock-page-model'
import { useStockResearch } from './useStockResearch'

const props = defineProps<{symbol:string}>()
const {result,busy,error,load} = useStockResearch(()=>props.symbol,'segments')
// 切换维度时单独选择最近披露期，避免不同口径跨期相加。
const rows = computed(()=>result.value?.items || [])
const groups = computed(()=>[...new Set(rows.value.map(row=>row.group))])
const selection = ref('')
const group = computed(()=>selection.value || groups.value[0])
const segment = computed(()=>rows.value.filter(row=>row.group===group.value))
const period = computed(()=>segment.value.map(row=>row.period).sort().at(-1))
</script>
<template>
  <section :aria-busy="busy">
    <p v-if="busy" role="status">正在读取主营收入…</p>
    <p v-else-if="error" role="alert">暂时无法读取业务细分
      <Primitive as="button" class="rounded-lg border-0 bg-transparent p-2 text-focus hover:bg-hovered" @click="load">重试</Primitive>
    </p>
    <p v-else-if="!rows.length">暂无可核实的业务细分</p>
    <template v-else>
      <h3 class="text-xl font-semibold">主营收入 · CNY</h3>
      <p class="mt-2 text-sm text-subtle">东方财富 · 报告期 {{ period }}</p>
      <ToggleGroupRoot :model-value="group" type="single" class="my-5 flex gap-2" aria-label="收入分类"
        @update:model-value="value=>{if(value)selection=String(value)}">
        <ToggleGroupItem v-for="name in groups" :key="name" :value="name"
          class="rounded-full border-0 bg-transparent px-4 py-2 font-sans text-sm text-subtle hover:bg-hovered data-[state=on]:bg-ink data-[state=on]:text-surface">{{ name }}</ToggleGroupItem>
      </ToggleGroupRoot>
      <div v-for="item in segment.filter(row=>row.period===period)" :key="item.name" class="detail-list-row flex justify-between gap-3 py-4">
        <span>{{ item.name }}</span><span>{{ stockAmount(item.income) }}</span>
      </div>
    </template>
  </section>
</template>
