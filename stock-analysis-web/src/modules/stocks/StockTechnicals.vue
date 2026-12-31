<script setup lang="ts">
import { Info } from '@lucide/vue'
import { ToggleGroupItem, ToggleGroupRoot, Primitive } from 'reka-ui'
import SectionLink from '../../components/ui/SectionLink.vue'
import RatingGauge from '../../components/ui/RatingGauge.vue'
import SkeletonBlock from '../../components/ui/SkeletonBlock.vue'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { getPageIndicators, getPageTechnicalRating, type StoredIndicator, type StoredRating } from './stock-page-api'
import { stockNumber } from './stock-page-model'

const props = defineProps<{ symbol: string; compact?: boolean }>()
const interval = ref('1D')
const rating = ref<StoredRating | null>(null)
const items = ref<StoredIndicator[]>([])
const busy = ref(false)
const error = ref('')

// 只提供后端可以核验的技术周期。
const intervals = [['1D', '日线'], ['1W', '周线'], ['1M', '月线']] as const

const groups = computed(() =>
  (props.compact ? [['overall', '总结']] : [['oscillator', '震荡指标'], ['overall', '总结'], ['ma', '移动平均线']]).map(([key, label]) => {
    const row = rating.value
    const counts = key === 'ma'
      ? [row?.ma_sell, row?.ma_neutral, row?.ma_buy]
      : key === 'oscillator'
        ? [row?.oscillator_sell, row?.oscillator_neutral, row?.oscillator_buy]
        : [row?.overall_sell, row?.overall_neutral, row?.overall_buy]
    const total = counts.reduce<number>((sum, value) => sum + (value ?? 0), 0)
    const score = !total ? null : key === 'overall' ? row!.overall_score : ((counts[2] ?? 0) - (counts[0] ?? 0)) / total
    const caption = score == null ? '—' : score < -0.5 ? '强烈卖出' : score < -0.1 ? '卖出' : score <= 0.1 ? '中立' : score <= 0.5 ? '买入' : '强烈买入'
    return { key, label, counts, score, caption }
  }),
)

const tables = computed(() => [
  ['震荡指标', items.value.filter(row => !/^(SMA|EMA)\d+$/.test(row.indicator_code))],
  ['移动平均线', items.value.filter(row => /^(SMA|EMA)\d+$/.test(row.indicator_code))],
] as const)

const infoHint = computed(() =>
  `FiReT ${rating.value?.calculation_version || ''} · ${rating.value?.as_of || '最新交易日'} · 不复权；综合分为全部有效技术指标信号均值。`.trim(),
)

let controller: AbortController | undefined
let revision = 0
let loadedSymbol = ''
const intervalCache = new Map<string, { rating: StoredRating | null; items: StoredIndicator[] }>()

const hasRatingData = computed(() => rating.value !== null)

// 概览与明细只使用同日、同周期、同复权及同计算版本的技术结果。
// 切换同一股票的日线/周线/月线时保留上一周期画面并命中本地缓存，避免仪表盘与数字闪烁。
async function load() {
  const id = ++revision
  controller?.abort()
  const current = (controller = new AbortController())
  const symbolChanged = loadedSymbol !== props.symbol
  if (symbolChanged) {
    loadedSymbol = props.symbol
    intervalCache.clear()
    rating.value = null
    items.value = []
  }
  error.value = ''
  if (!['1D', '1W', '1M'].includes(interval.value)) {
    busy.value = false
    return
  }
  const cacheKey = `${props.symbol}:${interval.value}`
  const cached = intervalCache.get(cacheKey)
  if (cached) {
    rating.value = cached.rating
    items.value = cached.items
    busy.value = false
    return
  }
  busy.value = true
  try {
    const [summary, details] = await Promise.all([
      getPageTechnicalRating(props.symbol, interval.value, current.signal),
      getPageIndicators(props.symbol, interval.value, current.signal),
    ])
    if (id !== revision) return
    const nextRating = summary.interval === interval.value ? summary.rating : null
    const nextItems = nextRating && details.as_of === nextRating.as_of && details.interval === interval.value
      ? details.items.filter(
          item => item.calculation_version === nextRating.calculation_version && item.adjust_mode === nextRating.adjust_mode,
        )
      : []
    rating.value = nextRating
    items.value = nextItems
    intervalCache.set(cacheKey, { rating: nextRating, items: nextItems })
  } catch (err) {
    if (id === revision && !current.signal.aborted) {
      console.warn('[StockTechnicals] Failed to load technicals:', err)
      error.value = '技术指标暂不可用'
    }
  } finally {
    if (id === revision) busy.value = false
  }
}

watch([() => props.symbol, interval], load, { immediate: true })
onBeforeUnmount(() => {
  revision++
  controller?.abort()
})
</script>

<template>
  <section class="stock-technicals" :class="{ 'is-compact-card': compact }" :aria-busy="busy">
    <header class="technical-head">
      <div class="technical-title-group">
        <SectionLink small :title="compact ? '技术指标' : '指标概览'" :to="compact ? `/symbols/${symbol.replace(':', '-')}/technicals` : undefined" />
        <p class="technical-subtitle">
          <span>总结指标的建议。</span>
          <span
            :data-cursor-hint="infoHint"
            :aria-description="infoHint"
            tabindex="0"
            class="technical-info"
            aria-label="技术指标计算口径"
          >
            <Info :size="15" />
          </span>
        </p>
      </div>
      <ToggleGroupRoot
        type="single"
        aria-label="技术周期"
        class="technical-intervals"
        :model-value="interval"
        @update:model-value="value => { if (value) interval = String(value) }"
      >
        <ToggleGroupItem
          v-for="[key, label] in intervals"
          :key="key"
          :value="key"
          :data-interval="key"
          :aria-selected="interval === key"
        >
          {{ label }}
        </ToggleGroupItem>
      </ToggleGroupRoot>
    </header>

    <p v-if="error" class="technical-empty" role="alert">
      {{ error }}
      <Primitive as="button" @click="load">重试</Primitive>
    </p>

    <div class="technical-gauges" :class="{ compact }">
      <section v-for="group in groups" :key="group.key" :class="{ summary: group.key === 'overall' }">
        <h3 v-if="!compact">{{ group.label }}</h3>
        <RatingGauge
          :score="group.score"
          :caption="group.caption"
          variant="technical"
          :size="compact || group.key === 'overall' ? 'lg' : 'md'"
          :busy="busy"
        />
        <div class="technical-counts" :class="{ 'is-refreshing': busy && hasRatingData }">
          <span v-for="(label, i) in ['卖出', '中立', '买入']" :key="label">
            <SkeletonBlock v-if="busy && !hasRatingData" inline width="26px" height="22px" radius="4px" class="mb-1.5" />
            <b v-else :class="i === 0 ? 'count-sell' : i === 2 ? 'count-buy' : ''">{{ group.counts[i] ?? '—' }}</b>
            {{ label }}
          </span>
        </div>
      </section>
    </div>

    <div v-if="!compact" class="technical-tables">
      <section v-for="[label, rows] in tables" :key="label">
        <h3>{{ label }}</h3>
        <table>
          <thead>
            <tr>
              <th>名称</th>
              <th>值</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <template v-if="busy && !rows.length">
              <tr v-for="n in 6" :key="`tech-skel-${n}`" aria-hidden="true">
                <td><SkeletonBlock width="92px" height="14px" radius="4px" /></td>
                <td><div class="flex justify-end"><SkeletonBlock width="58px" height="14px" radius="4px" /></div></td>
                <td><div class="flex justify-end"><SkeletonBlock width="42px" height="14px" radius="4px" /></div></td>
              </tr>
            </template>
            <tr v-for="row in rows" :key="row.indicator_code">
              <td>{{ row.indicator_code }}</td>
              <td>{{ stockNumber(row.value) }}</td>
              <td :class="{ buy: row.signal === 1, sell: row.signal === -1 }">
                {{ row.signal == null ? '—' : ['卖出', '中立', '买入'][row.signal + 1] || '—' }}
              </td>
            </tr>
          </tbody>
        </table>
        <p v-if="!rows.length && !busy" class="technical-empty">暂无指标</p>
      </section>
    </div>
  </section>
</template>

<style scoped>
.stock-technicals.is-compact-card {
  padding: 22px 24px 24px;
  border-radius: 16px;
  border: 1px solid color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 10%, transparent);
  background: color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 2%, transparent);
}
.technical-head {
  display: flex;
  flex-wrap: wrap;
  gap: 12px 16px;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 24px;
}
.technical-title-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.technical-subtitle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  font-size: 13px;
  line-height: 18px;
  color: var(--color-text-secondary, var(--region-muted, #787b86));
}
.technical-info {
  display: inline-flex;
  align-items: center;
  color: var(--color-text-secondary, var(--region-muted, #787b86));
  cursor: help;
}
.technical-info:hover {
  color: var(--color-text-primary, var(--region-ink, #f2f2f2));
}
.technical-intervals {
  display: inline-flex;
  gap: 4px;
  padding: 3px;
  border-radius: 10px;
  background: color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 6%, transparent);
}
.technical-intervals button,
.technical-empty button {
  flex-shrink: 0;
  white-space: nowrap;
  border: 0;
  border-radius: 7px;
  padding: 5px 11px;
  background: transparent;
  color: var(--color-text-secondary, var(--region-muted, #787b86));
  font-size: 13px;
  line-height: 18px;
  cursor: pointer;
}
.technical-intervals button[aria-selected=true] {
  background: var(--color-bg-primary, var(--region-bg, #000));
  color: var(--color-text-primary, var(--region-ink, #f2f2f2));
  font-weight: 600;
  box-shadow: 0 1px 3px rgb(0 0 0 / 0.16);
}
.technical-gauges {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 32px;
  margin-bottom: 48px;
}
.technical-gauges.compact {
  grid-template-columns: 1fr;
  margin-bottom: 0;
}
.technical-gauges section {
  text-align: center;
}
.technical-gauges h3 {
  margin: 0 0 12px;
  font-size: 16px;
  line-height: 24px;
  font-weight: 600;
  color: var(--color-text-primary, var(--region-ink, #f2f2f2));
}
.technical-counts {
  display: flex;
  justify-content: center;
  gap: 28px;
  margin-top: 20px;
  color: var(--color-text-secondary, var(--region-muted, #787b86));
  font-size: 13px;
  line-height: 18px;
  transition: opacity 160ms ease;
}
.technical-counts.is-refreshing {
  opacity: 0.72;
}
.technical-counts b {
  display: block;
  color: var(--color-text-primary, var(--region-ink, #f2f2f2));
  font-size: 18px;
  line-height: 24px;
  font-weight: 600;
  margin-bottom: 4px;
  font-variant-numeric: tabular-nums;
}
.technical-counts b.count-buy {
  color: #2962ff;
}
.technical-counts b.count-sell {
  color: #f23645;
}
.technical-tables {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 32px;
}
.technical-tables h3 {
  font-size: 20px;
  line-height: 28px;
  font-weight: 600;
  margin: 0 0 20px;
}
.technical-tables section {
  min-width: 0;
}
table {
  border-collapse: collapse;
  width: 100%;
  font-size: 14px;
  line-height: 20px;
}
td, th {
  text-align: right;
  padding: 14px 8px;
  border-bottom: 1px solid #787b8630;
  font-weight: 400;
}
td {
  font-variant-numeric: tabular-nums;
}
th {
  font-size: 12px;
  color: var(--color-text-secondary);
}
td:first-child, th:first-child {
  text-align: left;
}
.buy {
  color: var(--color-up, #f23645);
}
.sell {
  color: var(--color-down, #089981);
}
.technical-empty {
  font-size: 14px;
  color: var(--color-text-secondary);
  padding: 20px 0;
}
@media (max-width: 800px) {
  .technical-gauges, .technical-tables {
    grid-template-columns: 1fr;
  }
  .technical-gauges {
    gap: 36px;
  }
}
button:focus-visible {
  outline: 2px solid #2962ff;
  outline-offset: -2px;
}
</style>
