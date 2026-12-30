<script setup lang="ts">
import { computed } from 'vue'
import { HoverCardRoot, HoverCardTrigger, HoverCardPortal, HoverCardContent } from 'reka-ui'
import StockAvatar from './StockAvatar.vue'
import { stockPath, compact, number } from '../site/market-site-api'
import type { PreviewPoint, RegionQuote } from './api'
import StockPrice from './StockPrice.vue'
import StockIdentity from './StockIdentity.vue'
import StockSparkline from './StockSparkline.vue'

const props = defineProps<{
  row: RegionQuote
  metric: string
  delayed: boolean
  points?: PreviewPoint[]
  error?: boolean
  loading?: boolean
}>()

const emit = defineEmits<{ preview:[open:boolean] }>()
// 报价、预览和链接只引用当前行，跨榜出现同一股票时共享已发布的行情点。
const coverage = computed(() => {
  const first = props.points?.[0]?.time
  const last = props.points?.at(-1)?.time
  return first && last ? first.slice(11,16) + '–' + last.slice(11,16) : ''
})
const extra = computed(() => {
  if (props.metric === 'volume' && props.row.volume != null) return '成交量 ' + compact(props.row.volume) + ' 股'
  if (props.metric === 'volatile' && props.row.volatility != null) return '日内振幅 ' + number(props.row.volatility) + '%'
  return ''
})
</script>
<template>
  <HoverCardRoot :open-delay="250" :close-delay="130" @update:open="emit('preview',$event)">
    <HoverCardTrigger as-child>
      <slot v-if="$slots.trigger" name="trigger"/>
      <RouterLink v-else :to="stockPath(row.symbol)"
        class="group -mx-2 flex h-[68px] min-w-0 flex-1 items-center justify-between gap-2 rounded-lg px-2 hover:bg-hovered focus-visible:bg-hovered data-[state=open]:bg-hovered md:-mx-3 md:px-3">
        <StockIdentity :row="row" :delayed="delayed"/>
        <StockPrice :row="row" class="text-right" :badge="metric === 'gainers' || metric === 'losers'"/>
        <span v-if="extra" class="sr-only">{{ extra }}</span>
      </RouterLink>
    </HoverCardTrigger>
    <HoverCardPortal>
      <HoverCardContent side="top" align="start" :align-offset="20" :side-offset="5" :collision-padding="10"
        :style="{ '--region-rise': 'var(--color-up, #f23645)', '--region-fall': 'var(--color-down, #089981)' }"
        class="stock-preview z-[6002] box-border w-[340px] max-w-[calc(100vw-20px)] rounded-2xl border border-solid border-subtle/20 bg-preview p-4 font-sans text-base text-subtle tabular-nums shadow-lg">
        <div class="flex items-center gap-1.5 font-semibold">
          <StockAvatar :symbol="row.symbol" :name="row.name" :src="row.logo_url" class="grid size-6 place-items-center bg-hovered text-xs"/>
          <span class="truncate">{{ row.name }}</span>
        </div>
        <StockPrice :row="row" inline class="mt-3"/>
        <StockSparkline v-if="points && points.length > 1" :points="points" :change="row.change_percent"/>
        <div v-else class="grid h-20 place-items-center text-sm">{{ loading ? '加载中…' : error ? '分时数据加载失败' : '暂无可用分时走势' }}</div>
        <div class="flex justify-center gap-2 text-xs">
          <span>{{ points?.[0]?.time.slice(0,10) || row.as_of?.slice(0,10) }}</span>
          <span>{{ coverage }}</span>
          <span v-if="delayed">延时</span>
        </div>
        <RouterLink :to="{ path: '/chart/', query: { symbol: row.symbol, from: 'market' } }"
          class="mt-4 flex h-10 items-center justify-center rounded-lg border border-solid border-subtle bg-transparent font-semibold text-ink no-underline hover:bg-hovered">
          在超级图表上查看
        </RouterLink>
      </HoverCardContent>
    </HoverCardPortal>
  </HoverCardRoot>
</template>
