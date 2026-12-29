<script setup lang="ts">
import { computed } from 'vue'
import { Primitive } from 'reka-ui'
import { ChevronRight } from '@lucide/vue'
import { number, type MacroSeries } from '../site/market-site-api'
import SectionLink from '../../../components/ui/SectionLink.vue'
import { countryPath } from './macro-model'

const props = defineProps<{ title: string; category: string; codes: readonly string[]; rows: MacroSeries[] }>()
defineEmits<{ select: [code: string] }>()
const target = computed(() => ({ path: countryPath, query: { category: props.category } }))
// 按展示顺序选取接口返回的指标。未覆盖的项目不生成空行。
const items = computed(() => props.codes.flatMap(code => props.rows.filter(row => row.code === code)))
</script>
<template>
  <article class="min-w-0">
    <SectionLink small :title="title" :to="target"/>
    <table class="mt-5 w-full border-collapse text-left text-sm md:text-base">
      <thead class="text-sm text-subtle">
        <tr class="h-10 border-0 border-b border-solid border-subtle/20">
          <th class="font-normal">指标</th><th class="font-normal">阶段</th><th class="text-right font-normal">最新价</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in items" :key="row.code" class="group h-[50px] cursor-pointer border-0 border-solid border-subtle/20 not-last:border-b hover:bg-hovered focus-within:bg-hovered" @click="$emit('select',row.code)">
          <td class="pr-2">
            <Primitive as="button" type="button" class="border-0 bg-transparent p-0 text-left font-sans text-[length:inherit] font-medium text-ink group-hover:text-focus"
              :aria-label="'查看' + row.name + '历史走势'">{{ row.name }}</Primitive>
          </td>
          <td class="pr-2 whitespace-nowrap text-subtle">{{ row.points.at(-1)?.period_label ?? '—' }}</td>
          <td class="text-right font-medium whitespace-nowrap text-ink">{{ number(row.points.at(-1)?.value) }} <small class="text-xs font-normal text-subtle">{{ row.unit }}</small></td>
        </tr>
      </tbody>
    </table>
    <p v-if="!items.length" class="py-4 text-sm">暂无指标</p>
    <RouterLink :to="target" class="mt-5 inline-flex items-center font-medium hover:opacity-75">
      <span class="inline-flex items-center text-focus">查看所有{{ title }}指标<ChevronRight :size="16"/></span>
    </RouterLink>
  </article>
</template>
