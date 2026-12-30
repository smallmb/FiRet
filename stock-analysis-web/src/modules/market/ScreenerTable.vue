<script setup lang="ts">
import { computed } from 'vue'
import FlashNumber from '../../components/FlashNumber.vue'
import type { ScreenerStock } from './screener-api'
import { fieldValue, formatValue, SORTABLE_FIELDS, type ScreenerColumn } from './screener'

const props = defineProps<{
  items: ScreenerStock[]
  columns: ScreenerColumn[]
  sort: string
  order: 'asc' | 'desc'
  total: number
  busy: boolean
  message: string
}>()
const emit = defineEmits<{ sort: [field: string] }>()
const leftAligned = (kind: string) => ['text', 'period', 'rating'].includes(kind)

// 按本次列集合格式化一次，避免在模板中反复转换数值。
const rows = computed(() => props.items.map(item => ({ item, cells: props.columns.slice(1).map(column => ({
  column,
  value: fieldValue(item, column[0]),
  ...formatValue(fieldValue(item, column[0]), column[3], item),
})) })))
</script>

<template>
  <table class="table-hnkhljHP screener-table" :aria-busy="busy" aria-label="中国股票行情与财务数据">
    <thead>
      <tr class="row-KELY08jD">
        <th v-for="column in columns" :key="column[0]" class="cell-uLlsBC46 cell-hjxvJxl6"
          :class="{ 'cell-fixed-hjxvJxl6 onscroll-shadow': column[0] === 'TickerUniversal', sortableColumn: SORTABLE_FIELDS.has(column[0]) }"
          :data-field="column[0]" :tabindex="SORTABLE_FIELDS.has(column[0]) ? 0 : undefined"
          :aria-label="column[1] + (SORTABLE_FIELDS.has(column[0]) ? '，点击排序' : '')"
          :aria-sort="sort === column[0] ? (order === 'asc' ? 'ascending' : 'descending') : undefined"
          @click="emit('sort', column[0])"
          @keydown.enter.prevent="emit('sort', column[0])" @keydown.space.prevent="emit('sort', column[0])">
          <div class="cellWrapper-AGA4CHdX" :class="leftAligned(column[3]) ? 'left-AGA4CHdX' : 'right-AGA4CHdX'"
>
            <div class="headCellTitle-LSzeNK_2" :class="leftAligned(column[3]) ? 'left-LSzeNK_2' : 'right-LSzeNK_2'">
              <div class="upperLine-LSzeNK_2 upperLineThreeLine-LSzeNK_2">{{ column[1] }}
                <span v-if="column[0] === 'TickerUniversal'" class="screener-count">{{ total }}</span>
                <span v-if="sort === column[0]" aria-hidden="true">{{ order === 'asc' ? ' ↑' : ' ↓' }}</span>
              </div>
              <div v-if="column[2]" class="bottomLine-LSzeNK_2">{{ column[2] }}</div>
            </div>
          </div>
        </th>
      </tr>
    </thead>
    <tbody data-testid="selectable-rows-table-body">
      <tr v-for="{ item, cells } in rows" :key="item.symbol" class="row-KELY08jD listRow" :data-rowkey="item.symbol">
        <td class="cell-gfYX44Hu left-gfYX44Hu cell-fixed-gRRvTZHP onscroll-shadow">
          <span class="tickerCell-t7nCkzMw">
            <span></span>
            <img v-if="item.logo_url" :src="item.logo_url" :alt="item.name" loading="lazy"
              class="logo-VCNKubWq xsmall-VCNKubWq tickerLogo-t7nCkzMw wrapper-hct2yJvK" />
            <RouterLink class="tickerNameBox-t7nCkzMw tickerName-t7nCkzMw"
              :to="`/symbols/${item.symbol.replace(':', '-')}/`">{{ item.code }}</RouterLink>
            <RouterLink class="tickerDescription-WjYk5eOQ interactiveTickerDescription-WjYk5eOQ"
              :to="`/symbols/${item.symbol.replace(':', '-')}/`">{{ item.name }}</RouterLink>
            <div class="marksContainer-UiZ1dogR"><span class="dataMode-hemod8Gc"
></span></div>
          </span>
        </td>
        <td v-for="cell in cells" :key="cell.column[0]" class="cell-gfYX44Hu"
          :class="leftAligned(cell.column[3]) ? 'left-gfYX44Hu' : 'right-gfYX44Hu'" :data-field="cell.column[0]"
>
          <div v-if="cell.column[3] === 'rating' && cell.text !== '—'" class="container-qpkmsax8"
            :class="cell.text.includes('买') ? 'strong_buy-qpkmsax8' : cell.text.includes('卖') ? 'strong_sell-qpkmsax8' : 'neutral-qpkmsax8'">{{ cell.text }}</div>
          <span v-else-if="cell.color" :class="Number(cell.value) > 0 ? 'positive-zZRMXAIr' : Number(cell.value) < 0 ? 'negative-zZRMXAIr' : ''"><FlashNumber :value="typeof cell.value === 'number' ? cell.value : null" :text="cell.text" :identity="`${item.symbol}:${cell.column[0]}`" mode="tint" /></span>
          <template v-else-if="cell.column[0] === 'close'"><FlashNumber :value="typeof cell.value === 'number' ? cell.value : null" :text="cell.text" :identity="item.symbol" /><span v-if="cell.unit" class="currency-_W710Gzb"> {{ cell.unit }}</span></template>
          <template v-else>{{ cell.text }}<span v-if="cell.unit" class="currency-_W710Gzb"> {{ cell.unit }}</span></template>
        </td>
      </tr>
      <tr v-if="!items.length" class="row-KELY08jD"><td class="cell-gfYX44Hu left-gfYX44Hu" :colspan="columns.length" role="status">{{ busy ? '正在加载股票数据…' : message }}</td></tr>
    </tbody>
  </table>
</template>

<style scoped>
/* 保留原表格密度和固定代码列，防止长表头把代码列挤成竖排。 */
.screener-table { min-width: 1480px; width: 100%; }
.screener-table th:first-child, .screener-table td:first-child { min-width: 240px; }
.screener-table th { white-space: nowrap; }
.screener-table td { font-variant-numeric: tabular-nums; }
.screener-table .positive-zZRMXAIr { color: var(--color-up, #f23645); }
.screener-table .negative-zZRMXAIr { color: var(--color-down, #089981); }
.sortableColumn { cursor: pointer; }
.sortableColumn:focus-visible { outline: 2px solid #2962ff; outline-offset: -2px; }
.screener-count { margin-left: 8px; color: #787b86; font-weight: normal; }
</style>
