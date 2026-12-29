<script setup lang="ts">
import { computed, ref } from 'vue'
import { CollapsibleRoot, CollapsibleContent, CollapsibleTrigger, Primitive, ToggleGroupItem, ToggleGroupRoot } from 'reka-ui'
import { ChevronDown } from '@lucide/vue'
import SectionLink from '../../components/ui/SectionLink.vue'
import DetailFacts from '../instruments/detail/DetailFacts.vue'
import type { StockPageBundle } from './stock-page-api'
import { stockAmount, stockNumber } from './stock-page-model'
import { useStockResearch } from './useStockResearch'
import FinancialChart from './FinancialChart.vue'

const props = defineProps<{symbol: string; bundle: StockPageBundle}>()
const history = useStockResearch(() => props.symbol, 'employee-history')
const profile = useStockResearch(() => props.symbol, 'employees')
const scope = ref('annual')
const periods = computed(() => history.result.value?.items ?? [])
const company = computed(() => props.bundle.fundamentals.profile)
const headcount = computed(() => profile.result.value?.employee_count ?? company.value?.employee_count)
const annual = computed(() => new Map(props.bundle.reports
  .filter(row => ['annual','annual_ytd'].includes(row.report.report_type))
  .map(row => [row.report.report_period, row])))
// 只把与已披露年报同一天的人数用于人均计算，季度数据不折算成年报。
const fiscal = computed(() => periods.value.filter(row => annual.value.has(row.period)))
const rows = computed(() => scope.value==='annual' && fiscal.value.length ? fiscal.value : periods.value)
const chart = computed(() => rows.value.slice(0,10).reverse().map(row => ({
  period:row.period, metric:'员工人数', value:row.count
})))
function signed(value: number|null, percent=false) {
  return value==null?'—':(value>0?'+':'')+stockNumber(value,percent?2:0)+(percent?'%':'')
}
const facts = computed<[string,string][]>(() => {
  const latest = rows.value[0]
  if (!latest) return []
  const year = fiscal.value[0]
  const metrics = year && annual.value.get(year.period)?.metrics
  function average(key:string) {
    const metric = metrics?.[key]
    if (!year || metric?.value==null) return '—'
    return [stockAmount(metric.value/year.count),metric.currency].filter(Boolean).join(' ')
  }
  const change = latest.change==null?'—':signed(latest.change)+' ('+signed(latest.change_percent,true)+')'
  const parent = metrics?.net_profit?.value==null && metrics?.net_profit_parent?.value!=null
  return [
    [((scope.value==='annual' && fiscal.value.length)?'员工（FY）':'员工人数')+' · '+latest.period,stockNumber(latest.count,0)],
    ['同比变化',change],
    ['人均收入（FY）',average('revenue')],
    [parent?'人均归母净利润（FY）':'人均净利润（FY）',average(parent?'net_profit_parent':'net_profit')],
  ]
})
function retry() {
  if(history.error.value) void history.load()
  if(profile.error.value) void profile.load()
}
</script>
<template>
  <section class="min-w-0" :aria-busy="history.busy.value">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <SectionLink small title="雇员"/>
      <ToggleGroupRoot v-if="fiscal.length && fiscal.length!==periods.length" type="single" aria-label="员工报告期"
        :model-value="scope" @update:model-value="v=>{if(v)scope=String(v)}">
        <ToggleGroupItem v-for="[key,label] in [['annual','年报'],['all','全部报告期']] as const" :key="key" :value="key"
          class="rounded-lg border-0 bg-transparent px-3 py-2 font-sans text-sm text-subtle hover:bg-hovered data-[state=on]:bg-hovered data-[state=on]:text-ink">{{ label }}</ToggleGroupItem>
      </ToggleGroupRoot>
    </div>
    <template v-if="rows.length">
      <DetailFacts :rows="facts"/>
      <p class="mt-4 text-sm">
        <a :href="history.result.value?.source_url" target="_blank" rel="noopener noreferrer" class="hover:text-focus">Stock Analysis ↗</a>
        <span v-if="fiscal[0]"> · 人均数据按 {{ fiscal[0].period }} 年报及期末人数计算</span>
      </p>
      <CollapsibleRoot v-slot="{open}" class="mt-4">
        <CollapsibleTrigger class="inline-flex items-center gap-1 border-0 bg-transparent p-0 font-sans text-base text-focus">
          {{ open?'收起历史变化':'查看历史变化' }}<ChevronDown :size="16" :class="{'rotate-180':open}"/>
        </CollapsibleTrigger>
        <CollapsibleContent class="mt-5 grid min-w-0 grid-cols-1 items-center gap-8 lg:grid-cols-2">
          <FinancialChart v-if="chart.length>1" :data="chart"/>
          <div class="max-h-72 overflow-auto">
            <table class="w-full detail-data-table border-separate border-spacing-0 text-right text-sm tabular-nums">
              <thead class="sticky top-0 bg-surface"><tr><th class="py-3 text-left">报告期</th><th>人数</th><th>同比增减</th><th>同比</th></tr></thead>
              <tbody>
                <tr v-for="row in rows" :key="row.period" class="[&>*]:border-0 [&>*]:border-t [&>*]:border-solid [&>*]:border-subtle/20">
                  <td class="py-3 text-left">{{ row.period }}</td><td class="text-ink">{{ stockNumber(row.count,0) }}</td>
                  <td>{{ signed(row.change) }}</td><td>{{ signed(row.change_percent,true) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </CollapsibleContent>
      </CollapsibleRoot>
    </template>
    <p v-else-if="history.busy.value" class="mt-4" role="status">正在查询员工记录…</p>
    <p v-else-if="headcount" class="mt-4">员工人数 {{ stockNumber(headcount,0) }} · {{ profile.result.value?.employee_count ? profile.result.value.source : company?.source_api }} · 未提供统计期</p>
    <p v-else-if="!profile.busy.value" class="mt-4">暂无可核实的员工记录</p>
    <p v-if="history.error.value || (!rows.length && profile.error.value)" class="mt-4 text-sm" role="alert">
      {{ history.error.value?'员工历史':'公司资料' }}暂不可用
      <Primitive as="button" class="border-0 bg-transparent text-focus" @click="retry">重试</Primitive>
    </p>
  </section>
</template>
