<script setup lang="ts">
import { ChevronRight } from '@lucide/vue'
import SectionLink from '../../../components/ui/SectionLink.vue'
import StockPreview from './StockPreview.vue'
import { snapshotLabel, type Movers, type Region } from './api'

const props = defineProps<{ data: Movers; market: Region; refreshing?: boolean }>()
const emit = defineEmits<{ refresh: [] }>()
const lists = [
  ['volume', '最高成交量股票', 'active', '查看交易最活跃的所有股票'],
  ['volatile', '波动最大的股票', 'most-volatile', '查看价格变化最大的所有股票'],
  ['gainers', '股票赢家', 'gainers', '查看每日涨幅最大的所有股票'],
  ['losers', '股票输家', 'losers', '查看每日跌幅最大的所有股票'],
] as const

// 成交量走筛选器的股数排序，避免旧活跃榜页面按成交额展示。
function link(rank: string) {
  const query = props.market === 'HKEX' ? { market: 'HKEX' } : {}
  return rank === 'active'
    ? { path: '/markets/stocks-china/market-movers-all-stocks/', query: { ...query, screener_rank: rank } }
    : { path: '/markets/stocks-china/market-movers-' + rank + '/', query }
}
</script>
<template>
  <div v-if="data.is_partial || data.snapshot_stale" role="status" class="flex flex-wrap items-center gap-x-3 gap-y-1 pb-4 text-xs">
    <span>{{ snapshotLabel(data) }} · 已覆盖 {{ data.ranked_count }}/{{ data.quote_universe_count }}，排名暂不完整</span>
    <button type="button" class="border-0 bg-transparent text-focus hover:opacity-75 disabled:opacity-50"
      :disabled="refreshing" @click="emit('refresh')">{{ refreshing ? '刷新中…' : '刷新榜单' }}</button>
  </div>
  <div class="grid grid-cols-1 gap-14 lg:grid-cols-2 lg:gap-x-16 lg:gap-y-20">
    <article v-for="[key,title,rank,more] in lists" :key="key" class="min-w-0">
      <SectionLink small :title="title" :to="link(rank)"/>
      <div class="mt-5 grid grid-cols-1 gap-x-8 xl:gap-x-16" :class="{ 'md:grid-cols-2 lg:grid-cols-1 min-[90rem]:grid-cols-2': key === 'volume' || key === 'volatile' }">
        <div v-for="(row,index) in data[key]" :key="row.symbol"
          class="flex h-[77px] min-w-0 items-center border-0 border-solid border-subtle/20"
          :class="[index ? 'border-t' : '', index === 1 && (key === 'volume' || key === 'volatile') ? 'md:border-t-0 lg:border-t min-[90rem]:border-t-0' : '']">
          <StockPreview :row="row" :points="data.previews?.[row.symbol]" :error="data.preview_error"
            :metric="key" :delayed="data.snapshot_mode === 'intraday_delayed'"/>
        </div>
        <p v-if="!data[key]?.length" class="py-6 text-subtle">暂无行情</p>
      </div>
      <RouterLink :to="link(rank)" class="mt-5 inline-flex items-center gap-1 font-medium hover:opacity-75">
        <span class="inline-flex items-center text-focus">{{ more }}<ChevronRight :size="16"/></span>
      </RouterLink>
    </article>
  </div>
</template>
