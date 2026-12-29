<script setup lang="ts">

import { computed, ref } from 'vue'
import { DialogRoot, DialogTitle, DialogContent, Primitive, ToggleGroupRoot, ToggleGroupItem } from 'reka-ui'
import { ChartLine, ChartNoAxesCombined, Maximize, Minimize, ChevronRight } from '@lucide/vue'
import { number, type MacroSeries } from './market-site-api'
import { indicatorPath } from '../region/macro-model'
import MarketRail from '../region/MarketRail.vue'
import MacroHistory from '../region/MacroHistory.vue'

const props = defineProps<{ rows: MacroSeries[] }>()
const selected = defineModel<string>({ default: 'gdp_annual' })
const years = ref(10)
const step = ref(false)
const expanded = ref(false)
const primary = ['gdp_annual','gdp_yoy','gdp','lpr1','cpi_yoy','unemployment']
// 表格选中的其他指标临时放在首位，避免选中项留在可视范围外。
const choices = computed(() => {
  const codes = primary.includes(selected.value) ? primary : [selected.value, ...primary]
  return codes.flatMap(code => props.rows.filter(row => row.code === code))
})
const active = computed(() => choices.value.find(row => row.code === selected.value) ?? choices.value[0] ?? props.rows[0])

// 使用站内全屏弹层，支持浏览器不允许系统全屏时的键盘关闭和焦点约束。
</script>
<template>
  <DialogRoot v-if="active" v-model:open="expanded">
    <Teleport to="body" :disabled="!expanded">
      <component :is="expanded ? DialogContent : 'div'" :aria-describedby="undefined"
        class="region-view flex min-w-0 flex-col bg-surface font-sans text-subtle tabular-nums"
        :class="{ 'fixed inset-0 z-[6100] overflow-y-auto p-4 md:p-8': expanded }">
        <DialogTitle v-if="expanded" class="sr-only">主要经济指标</DialogTitle>
        <MarketRail label="经济指标">
          <Primitive v-for="row in choices" :key="row.code" as="button" type="button"
            :aria-pressed="active.code === row.code" @click="selected = row.code"
            class="flex h-[68px] w-52 shrink-0 flex-col items-start justify-center rounded-full border-0 bg-transparent px-5 text-left font-sans text-base leading-6 font-semibold text-subtle hover:bg-hovered aria-pressed:bg-hovered md:w-[calc((100cqw-64px)/3)] xl:w-[calc((100cqw-96px)/4)]">
            <span class="w-full truncate">{{ row.name }}</span>
            <span class="text-ink">{{ number(row.points.at(-1)?.value) }} <small class="text-xs font-normal text-subtle">{{ row.unit }}</small></span>
          </Primitive>
        </MarketRail>
        <MacroHistory class="mt-8 h-[260px] md:h-[320px]" :class="{'grow':expanded}" :row="active" :years="years" :step="step"/>
        <div class="mt-6 flex flex-wrap items-center justify-between gap-4">
          <ToggleGroupRoot type="single" :model-value="years" @update:model-value="v => { if (typeof v === 'number') years = v }" aria-label="经济指标时间范围" class="flex gap-1">
            <ToggleGroupItem v-for="n in [1,5,10,25,0]" :key="n" :value="n"
              class="h-10 rounded-lg border-0 bg-transparent px-2 font-sans text-sm font-semibold whitespace-nowrap text-subtle hover:bg-hovered data-[state=on]:bg-hovered data-[state=on]:text-ink md:h-12 md:px-5 md:text-base">
              {{ n ? n + '年' : '全部' }}
            </ToggleGroupItem>
          </ToggleGroupRoot>
          <div class="flex items-center gap-2">
            <RouterLink class="mr-3 inline-flex items-center font-medium hover:opacity-75" :to="indicatorPath(active.code)">
              <span class="inline-flex items-center text-focus">查看指标<ChevronRight :size="16"/></span>
            </RouterLink>
            <Primitive :data-cursor-hint="item ? '阶梯线' : '折线'" :aria-description="item ? '阶梯线' : '折线'" v-for="item in [false,true]" :key="String(item)" as="button" type="button"
              :aria-label="item ? '阶梯线' : '折线'" :aria-pressed="step === item"
              class="grid size-10 place-items-center rounded-lg border border-solid border-subtle/35 bg-transparent text-ink hover:bg-hovered aria-pressed:bg-hovered md:size-12" @click="step = item">
              <component :is="item ? ChartNoAxesCombined : ChartLine" :size="21" :stroke-width="1.4"/>
            </Primitive>
            <Primitive as="button" type="button" :aria-label="expanded ? '退出全屏' : '全屏'" @click="expanded = !expanded"
              class="ml-2 grid size-10 place-items-center rounded-lg border border-solid border-subtle/35 bg-transparent text-ink hover:bg-hovered md:size-12">
              <component :is="expanded ? Minimize : Maximize" :size="19" :stroke-width="1.4"/>
            </Primitive>
          </div>
        </div>
      </component>
    </Teleport>
  </DialogRoot>
</template>
