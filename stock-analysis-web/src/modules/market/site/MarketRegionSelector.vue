<script setup lang="ts">
import { useRouter } from 'vue-router'
import { SelectRoot, SelectTrigger, SelectPortal, SelectContent, SelectViewport, SelectItem, SelectItemText, SelectItemIndicator } from 'reka-ui'
import { ChevronDown, Check } from '@lucide/vue'
import type { Region } from '../region/api'

// 路由决定当前地区，返回和刷新都可恢复选中项。
defineProps<{ market: Region }>()
const router = useRouter()
const regions = {
  CN: { name: '中国大陆', flag: '/assets/7303ab24661c5848-CN.svg' },
  HKEX: { name: '中国香港', flag: '/assets/hong-kong-flag.svg' },
}
function select(value: unknown) {
  if (value === 'CN' || value === 'HKEX') void router.push({ path: '/markets/china/', query: value === 'HKEX' ? { market: value } : {} })
}
</script>
<template>
  <nav aria-label="面包屑导航" class="flex gap-3 text-sm text-subtle">
    <RouterLink to="/markets/">市场</RouterLink><span>/</span><span aria-current="page">{{ regions[market].name }}</span>
  </nav>
  <h1 class="flex justify-center pt-10 pb-12 md:pb-14">
    <SelectRoot :model-value="market" @update:model-value="select">
      <SelectTrigger class="group inline-flex items-center gap-3 rounded-2xl border-0 bg-transparent px-3 py-1 font-sans text-[32px] leading-[1.14] font-semibold text-ink hover:bg-hovered md:text-[48px] xl:text-[56px]" aria-label="选择市场地区">
        <img :src="regions[market].flag" alt="" class="size-[1em] rounded-full">{{ regions[market].name }}
        <ChevronDown class="size-[0.6em] motion-safe:transition-transform group-data-[state=open]:rotate-180" :stroke-width="4"/>
      </SelectTrigger>
      <SelectPortal>
        <SelectContent position="popper" :side-offset="6" class="z-[6010] min-w-[var(--reka-select-trigger-width)] rounded-xl bg-surface p-1 font-sans text-ink shadow-xl ring-1 ring-subtle/30">
          <SelectViewport>
            <SelectItem v-for="(region,key) in regions" :key="key" :value="key" class="flex cursor-pointer items-center gap-3 rounded-lg px-4 py-3 outline-none data-[highlighted]:bg-hovered">
              <img :src="region.flag" alt="" class="size-6 rounded-full"><SelectItemText>{{ region.name }}</SelectItemText>
              <SelectItemIndicator class="ml-auto"><Check class="size-5 text-focus"/></SelectItemIndicator>
            </SelectItem>
          </SelectViewport>
        </SelectContent>
      </SelectPortal>
    </SelectRoot>
  </h1>
</template>
