<script setup lang="ts">
import { ref } from 'vue'
import { CollapsibleRoot, CollapsibleTrigger, CollapsibleContent } from 'reka-ui'
import { ChevronDown } from '@lucide/vue'
import { stockPath } from '../site/market-site-api'
import type { Listing, Report } from './api'
import StockIdentity from './StockIdentity.vue'

defineProps<{ rows: (Listing | Report)[]; reports?: boolean }>()
const expanded = ref(false)
// 日期按来源的自然日展示。财报保留披露日和报告期，上市资料不替代发行预告。
const dateOf = (row: Listing | Report) => 'listing_date' in row ? row.listing_date : row.disclosure_date
const eps = (value: number | null) => value == null ? '—' : value.toLocaleString('zh-CN', { maximumFractionDigits: 4 })
</script>
<template>
  <CollapsibleRoot v-model:open="expanded">
    <div class="mt-6 flex justify-between gap-x-3 text-xs">
      <span>{{ reports ? '最近披露' : '最近上市' }}</span>
      <span class="ml-auto" :class="reports ? 'max-md:hidden' : 'pr-3'">{{ reports ? '报告期' : '交易所' }}</span>
      <span v-if="reports" class="min-w-24 text-right">基本每股收益</span>
    </div>
    <template v-for="(group,i) in [rows.slice(0,3), rows.slice(3)]" :key="i">
      <component :is="i ? CollapsibleContent : 'div'">
        <RouterLink v-for="row in group" :key="row.symbol + ('report_period' in row ? row.report_period : '')"
          :to="stockPath(row.symbol) + (reports ? 'financials-overview/' : '')"

          class="flex min-h-20 items-center gap-3 border-0 border-b border-solid border-subtle/20 py-3 hover:bg-hovered">
          <time :datetime="dateOf(row)" class="w-14 shrink-0 rounded-md bg-hovered py-1 text-center text-xs">
            {{ dateOf(row).slice(0,4) }}<br>{{ dateOf(row).slice(5) }}
          </time>
          <StockIdentity :row="row" class="min-w-0 flex-1"/>
          <template v-if="'report_period' in row">
            <span class="hidden text-sm md:inline">{{ row.report_period }}</span>
            <span class="min-w-24 text-right text-sm text-ink">
              <span class="block text-xs text-subtle md:hidden">{{ row.report_period }}</span>
              {{ eps(row.eps) }} <small v-if="row.eps != null">{{ row.currency }}</small>
            </span>
          </template>
          <span v-else class="pr-3 text-sm">{{ row.symbol.split(':')[0] }}</span>
        </RouterLink>
      </component>
    </template>
    <CollapsibleTrigger v-if="rows.length > 3" class="mt-4 inline-flex items-center gap-1 border-0 bg-transparent p-0 font-sans text-base font-medium text-focus hover:opacity-75">
      {{ expanded ? '收起' : '查看更多' }}{{ reports ? '财报' : '上市记录' }}
      <ChevronDown :size="16" :class="{ 'rotate-180': expanded }"/>
    </CollapsibleTrigger>
  </CollapsibleRoot>
</template>
