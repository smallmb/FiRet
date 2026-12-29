<script setup lang="ts">
import { Primitive } from 'reka-ui'
import { useStockResearch } from './useStockResearch'

const props = defineProps<{ symbol: string }>()
// 仅在预测详情页请求收益预测，来源异常不影响月度评级的加载。
const { result, busy, error, load } = useStockResearch(() => props.symbol, 'eps-estimates')
</script>

<template>
  <section class="mb-10" :aria-busy="busy">
    <h3 class="mb-4 text-xl font-semibold">每股收益预测 · CNY</h3>
    <p v-if="busy" role="status">正在查询每股收益预测…</p>
    <p v-else-if="error" role="alert">每股收益预测暂不可用
      <Primitive as="button" class="border-0 bg-transparent text-focus" @click="load">重试</Primitive>
    </p>
    <template v-else-if="result?.items?.length">
      <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div v-for="item in result.items" :key="item.year" class="grid gap-2 rounded-2xl border border-solid border-subtle/25 p-5">
          <span>{{ item.year }} 年 · {{ item.count }} 家机构</span>
          <strong class="text-2xl font-semibold text-ink">{{ item.mean.toFixed(2) }}</strong>
          <span class="text-sm">区间 {{ item.low.toFixed(2) }} – {{ item.high.toFixed(2) }}</span>
        </div>
      </div>
      <p class="mt-3 text-sm">东方财富 · 近 90 天研报。各财年按机构取最新预测后计算均值。</p>
    </template>
    <p v-else>近 90 天暂无每股收益预测</p>
  </section>
</template>
