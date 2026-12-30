<script setup lang="ts">
import { computed, ref } from 'vue'
import { ChevronDown } from '@lucide/vue'
import StockIdentity from '../region/StockIdentity.vue'
import type { Listing, Report } from '../region/api'
import { stockPath } from './market-site-api'

const props = defineProps<{ rows: (Listing | Report)[]; reports?: boolean }>()
const expanded = ref(false)
// 只展示已披露的每股收益和真实上市日期，不用当前价格代替发行价。
const limit = computed(() => props.reports ? 6 : 2)
// 同一公司可能同日补发多期财报，折叠时优先展示不同公司。
const visible = computed(() => {
  if (expanded.value) return props.rows
  const seen = new Set<string>()
  return props.rows.filter(row => {
    if (seen.has(row.symbol)) return false
    seen.add(row.symbol)
    return true
  }).slice(0,limit.value)
})
const dateOf = (row: Listing | Report) => 'listing_date' in row ? row.listing_date : row.disclosure_date
</script>
<template>
  <div :class="{listings:!reports}">
    <div v-for="column in (reports?1:Math.min(2,visible.length))" :key="column">
      <div class="labels"><span>{{ reports?'最近披露':'最近上市' }}</span><span>{{ reports?'报告期':'交易所' }}</span><span v-if="reports">基本每股收益</span></div>
      <RouterLink v-for="row in visible.filter((_,i)=>reports || i%2===column-1)" :key="row.symbol+dateOf(row)+('report_period' in row?row.report_period:'')"
        :to="stockPath(row.symbol)+(reports?'financials-overview/':'')" class="record hover-row group">
        <time :datetime="dateOf(row)">{{ dateOf(row).slice(0,4) }}<br>{{ dateOf(row).slice(5) }}</time>
        <StockIdentity :row="row" class="identity"/>
        <template v-if="'report_period' in row">
          <span>{{ row.report_period }}</span>
          <span>{{ row.eps == null ? '—' : row.eps.toLocaleString('zh-CN',{maximumFractionDigits:4}) }} <small v-if="row.eps!=null">{{ row.currency }}</small></span>
        </template>
        <span v-else>{{ row.symbol.split(':')[0] }}</span>
      </RouterLink>
    </div>
  </div>
  <button v-if="expanded || rows.length>visible.length" :aria-expanded="expanded" @click="expanded=!expanded">
    {{ expanded?'收起':'查看更多' }}{{ reports?'财报':'上市记录' }}<ChevronDown :size="16" :style="{transform:expanded?'rotate(180deg)':''}"/>
  </button>
</template>
<style scoped>
.listings{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:64px}
.labels,.record{display:flex;align-items:center;gap:12px;font-size:14px;text-align:right}
.labels{font-size:12px;color:var(--region-muted);padding-bottom:9px}
.labels span:first-child{margin-right:auto}
.identity{flex:1;min-width:0;text-align:left}
.labels span:last-child,.record>span:last-child{width:105px}
.record{min-height:91px;border-top:1px solid var(--line)}
.labels+.record{border:0}
time{background:var(--region-hover);border-radius:7px;font-size:12px;padding:6px;text-align:center}
button{display:inline-flex;align-items:center;font:inherit;color:var(--region-focus);padding:0;border:0;background:none;margin-top:16px}
</style>
