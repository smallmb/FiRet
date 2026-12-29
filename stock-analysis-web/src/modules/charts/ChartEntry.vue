<script setup lang="ts">
import { computed, defineAsyncComponent } from 'vue'
import { useRoute } from 'vue-router'

// 其他图表工具保持原入口。证券变化时销毁上一张图及所有监听。
const route = useRoute()
// 证券图表直接挂载 Vue 工作区，刷新时继续按交易所和代码读取。
const NativeChartPage = defineAsyncComponent(() => import('./native/NativeChartPage.vue'))
const MarketStockChart = defineAsyncComponent(() => import('./MarketStockChart.vue'))
const symbol = computed(() => {
  const code = String(route.query.symbol ?? '')
  return route.query.from === 'market' && /^(?:(?:SSE|SZSE|BSE):\d{6}|HKEX:\d{1,5})$/.test(code) ? code : ''
})
</script>
<template>
  <MarketStockChart v-if="symbol" :key="symbol" :symbol="symbol"/>
  <NativeChartPage v-else :key="String(route.query.symbol)"/>
</template>
