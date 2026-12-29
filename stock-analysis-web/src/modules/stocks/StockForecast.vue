<script setup lang="ts">
import { Primitive } from 'reka-ui'
import EpsEstimates from './EpsEstimates.vue'
import MonthlyRatings from './MonthlyRatings.vue'
import SectionLink from '../../components/ui/SectionLink.vue'
import { useStockResearch } from './useStockResearch'

const props = defineProps<{ symbol: string; compact?: boolean }>()
const { result, busy, error, load } = useStockResearch(() => props.symbol, 'analyst-ratings')
</script>
<template>
  <section class="min-w-0 text-subtle" :aria-busy="busy">
    <template v-if="!compact">
      <h2 class="mb-6 text-2xl font-semibold md:text-[28px]">预测</h2>
      <EpsEstimates v-if="!symbol.startsWith('HKEX:')" :symbol="symbol" />
    </template>
    <SectionLink small title="分析师评级" :to="compact?'/symbols/'+symbol.replace(':','-')+'/forecast-price-target/':undefined"/>
    <p v-if="busy" class="pt-5" role="status">正在查询评级…</p>
    <p v-else-if="error" class="pt-5" role="alert">评级来源暂不可用
      <Primitive as="button" class="border-0 bg-transparent text-focus" @click="load">重试</Primitive>
    </p>
    <!-- 仅展示校验通过的月度分布，不把旧版接口的研报条目作为评级。 -->
    <MonthlyRatings v-else-if="result?.method==='monthly' && result.months?.length"
      :key="symbol" :months="result.months" :source="result.source_url" />
    <p v-else class="pt-5">{{ result?.status === 'unsupported' ? '暂无该市场的评级来源' : '暂无可核实的月度分析师评级' }}</p>
  </section>
</template>
