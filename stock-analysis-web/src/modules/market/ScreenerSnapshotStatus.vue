<script setup lang="ts">
import { computed } from 'vue'
import type { ScreenerResult } from './screener-api'

const props = defineProps<{ snapshot: NonNullable<ScreenerResult['snapshot']>; market: 'CN' | 'HKEX' }>()
const number = (value: number) => value.toLocaleString('en-US')
const time = computed(() => props.snapshot.quote_as_of?.slice(11, 16))
</script>

<template>
  <div class="screener-snapshot-status" role="status">
    <span>{{ market === 'CN' ? '沪深北 A 股' : '香港股票' }}</span>
    <span>{{ snapshot.session_date }} · {{ snapshot.snapshot_mode === 'intraday_delayed' ? '盘中延时' : '收盘' }}<template v-if="time"> · 截至 {{ time }}</template></span>
    <span :class="{ 'snapshot-warning': snapshot.is_partial || snapshot.snapshot_stale }">
      已覆盖 {{ number(snapshot.ranked_count) }}/{{ number(snapshot.universe_count) }} · {{ snapshot.is_partial ? '排名暂不完整' : '数据完整' }}
    </span>
    <span v-if="snapshot.snapshot_stale" class="snapshot-warning">最新数据待更新</span>
  </div>
</template>

<style scoped>
.screener-snapshot-status {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  padding: 8px 0 12px;
  color: var(--color-text-secondary, #787b86);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}
.snapshot-warning { color: var(--color-warning, #b7791f); }
</style>
