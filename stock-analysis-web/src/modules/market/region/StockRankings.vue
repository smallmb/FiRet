<script setup lang="ts">
import { computed } from 'vue'
import { CheckCircle2, ChevronRight, RefreshCw } from '@lucide/vue'
import SectionLink from '../../../components/ui/SectionLink.vue'
import { number } from '../site/market-site-api'
import StockPreview from './StockPreview.vue'
import type { Movers, Region } from './api'

const props = defineProps<{ data: Movers; market: Region; refreshing?: boolean }>()
const emit = defineEmits<{ refresh: [] }>()
const lists = [
  ['volume', '最高成交量股票', 'active', '查看交易最活跃的所有股票'],
  ['volatile', '波动最大的股票', 'most-volatile', '查看价格变化最大的所有股票'],
  ['gainers', '股票赢家', 'gainers', '查看每日涨幅最大的所有股票'],
  ['losers', '股票输家', 'losers', '查看每日跌幅最大的所有股票'],
] as const

const sessionTime = computed(() => props.data.quote_as_of?.slice(11, 16) || '')
const isDelayed = computed(() => props.data.snapshot_mode === 'intraday_delayed')

// 成交量走筛选器的股数排序，避免旧活跃榜页面按成交额展示。
function link(rank: string) {
  const query = props.market === 'HKEX' ? { market: 'HKEX' } : {}
  return rank === 'active'
    ? { path: '/markets/stocks-china/market-movers-all-stocks/', query: { ...query, screener_rank: rank } }
    : { path: '/markets/stocks-china/market-movers-' + rank + '/', query }
}
</script>
<template>
  <div class="rankings-shell">
    <div v-if="data.session_date || data.is_partial || data.snapshot_stale" role="status" class="mb-5 flex flex-wrap items-center gap-2 text-xs tabular-nums">
      <span v-if="data.session_date" class="status-pill status-pill-session">
        <span class="status-dot" :class="isDelayed ? 'is-delayed' : 'is-closed'" aria-hidden="true"/>
        <span>{{ data.session_date }}</span>
        <span class="status-sep" aria-hidden="true">·</span>
        <span>{{ isDelayed ? '盘中延时' : '收盘' }}</span>
        <template v-if="sessionTime">
          <span class="status-sep" aria-hidden="true">·</span>
          <span>截至 {{ sessionTime }}</span>
        </template>
      </span>
      <span v-if="data.is_partial" class="status-pill status-pill-warn">
        已覆盖 {{ number(data.ranked_count) }}/{{ number(data.quote_universe_count) }} · 排名暂不完整
      </span>
      <span v-else-if="data.ranked_count > 0 && data.quote_universe_count > 0" class="status-pill status-pill-ok">
        <CheckCircle2 :size="12" aria-hidden="true"/>
        <span>已覆盖 {{ number(data.ranked_count) }}/{{ number(data.quote_universe_count) }} · 数据完整</span>
      </span>
      <span v-if="data.snapshot_stale" class="status-pill status-pill-warn">
        最新数据待更新
      </span>
      <button v-if="data.is_partial || data.snapshot_stale" type="button" class="status-pill status-pill-action"
        :disabled="refreshing" @click="emit('refresh')">
        <RefreshCw :size="12" :class="{ 'animate-spin': refreshing }" aria-hidden="true"/>
        <span>{{ refreshing ? '刷新中…' : '刷新榜单' }}</span>
      </button>
    </div>
    <div class="rankings-grid">
      <article v-for="[key,title,rank,more] in lists" :key="key" class="ranking-card min-w-0">
        <SectionLink small :title="title" :to="link(rank)"/>
        <div class="ranking-rows mt-4" :class="{ 'is-paired': key === 'volume' || key === 'volatile' }">
          <div v-for="(row,index) in data[key]" :key="row.symbol"
            class="ranking-row flex h-[77px] min-w-0 items-center border-0 border-solid border-subtle/20"
            :class="{ 'is-first': index === 0, 'is-second': index === 1 }">
            <StockPreview :row="row" :points="data.previews?.[row.symbol]" :error="data.preview_error"
              :metric="key" :delayed="isDelayed"/>
          </div>
          <p v-if="!data[key]?.length" class="py-6 text-subtle">暂无行情</p>
        </div>
        <RouterLink :to="link(rank)" class="mt-4 inline-flex items-center gap-1 font-medium hover:opacity-75">
          <span class="inline-flex items-center text-focus">{{ more }}<ChevronRight :size="16"/></span>
        </RouterLink>
      </article>
    </div>
  </div>
</template>
<style scoped>
.rankings-shell {
  container-type: inline-size;
}
.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 28px;
  padding: 3px 10px;
  border-radius: 999px;
  font-weight: 500;
  line-height: 18px;
  white-space: nowrap;
}
.status-pill-session {
  border: 1px solid color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 12%, transparent);
  background: color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 4%, transparent);
  color: var(--region-ink, var(--color-text-primary, #ddd));
}
.status-sep {
  opacity: 0.45;
}
.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 999px;
  flex-shrink: 0;
}
.status-dot.is-delayed {
  background: var(--region-lag, #ff9800);
}
.status-dot.is-closed {
  background: var(--region-muted, #787b86);
}
.status-pill-warn {
  border: 1px solid color-mix(in srgb, var(--region-lag, #ff9800) 35%, transparent);
  background: color-mix(in srgb, var(--region-lag, #ff9800) 12%, transparent);
  color: var(--region-lag, #ff9800);
}
.status-pill-ok {
  border: 1px solid color-mix(in srgb, #089981 32%, transparent);
  background: color-mix(in srgb, #089981 10%, transparent);
  color: #089981;
}
.status-pill-action {
  border: 1px solid color-mix(in srgb, var(--region-focus, #2962ff) 35%, transparent);
  background: color-mix(in srgb, var(--region-focus, #2962ff) 10%, transparent);
  color: var(--region-focus, #2962ff);
  font: inherit;
  font-weight: 500;
  cursor: pointer;
}
.status-pill-action:hover:not(:disabled) {
  background: color-mix(in srgb, var(--region-focus, #2962ff) 18%, transparent);
}
.status-pill-action:disabled {
  opacity: 0.55;
  cursor: wait;
}
.rankings-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 44px;
}
.ranking-card {
  container-type: inline-size;
}
.ranking-rows {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  column-gap: 32px;
}
.ranking-row {
  border-top-width: 1px;
}
.ranking-row.is-first {
  border-top-width: 0;
}
@container (min-width: 860px) {
  .rankings-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    column-gap: 56px;
    row-gap: 56px;
  }
}
@container (min-width: 600px) {
  .ranking-rows.is-paired {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .ranking-rows.is-paired .ranking-row.is-second {
    border-top-width: 0;
  }
}
</style>
