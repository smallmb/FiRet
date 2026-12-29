<script setup lang="ts">
import { computed,ref } from 'vue'
import type { StockPageBundle } from './stock-page-api'
import { financialPeriods } from './stock-page-model'
import { ToggleGroupRoot, ToggleGroupItem } from 'reka-ui'
import SectionLink from '../../components/ui/SectionLink.vue'
import FinancialChart from './FinancialChart.vue'
const props=defineProps<{symbol:string;bundle:StockPageBundle}>()
// 概览保留各业务区块，数值只取当前接口返回的数据，不用零值替代缺失记录。
const annual=ref(true)
const periods=computed(()=>financialPeriods(props.bundle.trends,annual.value))
function series(fields:[string,string][]){return periods.value.flatMap(row=>fields.flatMap(([key,label])=>row.metrics[key]?.value==null?[]:[{period:row.period,metric:label,value:row.metrics[key]!.value!,currency:row.metrics[key]!.currency,unit:row.metrics[key]!.unit}]))}
const link=(tab:string)=>`/symbols/${props.symbol.replace(':','-')}/${tab}/`
</script>
<template>
  <section>
    <div class="mb-6 flex flex-wrap items-center justify-between gap-4">
      <SectionLink small title="财务指标" :to="link('financials-overview')"/>
      <ToggleGroupRoot type="single" aria-label="财务周期" :model-value="annual?'annual':'quarter'" @update:model-value="value=>{if(value)annual=value==='annual'}">
        <ToggleGroupItem v-for="[value,label] in [['annual','年度'],['quarter','季度']] as const" :key="value" :value="value"
          class="rounded-lg border-0 bg-transparent px-3 py-2 font-sans text-base text-subtle hover:bg-hovered data-[state=on]:bg-hovered data-[state=on]:text-ink">{{ label }}</ToggleGroupItem>
      </ToggleGroupRoot>
    </div>
    <div class="grid min-w-0 grid-cols-1 gap-8 md:grid-cols-2 [&_section]:min-w-0 [&_h3]:pb-4 [&_h3]:text-xl [&_h3]:font-semibold"><section><h3>表现</h3><FinancialChart :data="series([['revenue','收入'],['net_profit','净收入']])"/></section><section><h3>收入、成本与净利润</h3><FinancialChart :data="series([['revenue','收入'],['cost_of_revenue','营业成本'],['net_profit','净收入']])"/></section><section><h3>负债与现金流</h3><FinancialChart :data="series([['total_liabilities','负债'],['operating_cash_flow','经营现金流'],['cash_and_cash_equivalents','现金等价物']])"/></section><section><h3>每股收益</h3><FinancialChart kind="line" :data="series([['eps_basic','基本每股收益']])"/></section></div></section>
</template>
