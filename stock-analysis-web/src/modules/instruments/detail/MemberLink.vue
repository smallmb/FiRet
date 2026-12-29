<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue'
import StockAvatar from '../../market/region/StockAvatar.vue'
import StockPreview from '../../market/region/StockPreview.vue'
import type { PreviewPoint, RegionQuote } from '../../market/region/api'
import { stockPath } from '../../market/site/market-site-api'
import { getPageBars } from '../../stocks/stock-page-api'
import { sessionPoints } from './useHistory'
import type { Member } from './member-model'

const props = defineProps<{ item: Member }>()
const quote = computed<RegionQuote>(() => {
  const item = props.item
  return {
    name: item.name || item.symbol, symbol: item.symbol, code: item.symbol.split(':')[1]!,
    price: item.price ?? null, change_percent: item.change_percent ?? null,
    currency: item.currency || '', volume: item.volume ?? null, as_of: item.as_of ?? undefined,
    logo_url: item.logo_url
  }
})
const open = ref(false)
const busy = ref(false)
const error = ref(false)
const points = shallowRef<PreviewPoint[]>([])
// 仅悬停停留后读取该行。快照更新时失效，跨日或晚于当前报价的点不混入预览。
watch([open, () => props.item.as_of], async ([visible, stamp], [, previous], cleanup) => {
  if (stamp !== previous) points.value = []
  if (!visible || !stamp || points.value.length) return
  const controller = new AbortController()
  cleanup(() => controller.abort())
  busy.value = true
  error.value = false
  try {
    const { data } = await getPageBars(props.item.symbol, '1m', 'none', controller.signal, true)
    if (controller.signal.aborted || data.session_date !== stamp.slice(0,10)) return
    points.value = sessionPoints(data).flatMap(row =>
      typeof row.time === 'string' && Date.parse(row.time) <= Date.parse(stamp)
        ? [{ time:row.time, value:row.close }] : [])
  } catch {
    if (!controller.signal.aborted) error.value = true
  } finally {
    if (!controller.signal.aborted) busy.value = false
  }
})
</script>
<template>
  <StockPreview :row="quote" metric="member" :delayed="false" :points="points" :loading="busy" :error="error" @preview="open=$event">
    <template #trigger>
      <RouterLink :to="stockPath(item.symbol)" class="inline-flex min-h-8 items-center gap-2 align-middle">
        <StockAvatar :symbol="quote.symbol" :name="quote.name" :src="quote.logo_url" class="grid size-6 place-items-center bg-hovered text-xs"/>
        <span class="rounded-md bg-hovered px-2 py-1 text-xs font-semibold text-ink group-hover:bg-selection group-hover:text-white">{{ quote.code }}</span>
        <span class="max-w-20 truncate md:max-w-44">{{ quote.name }}</span>
      </RouterLink>
    </template>
  </StockPreview>
</template>
