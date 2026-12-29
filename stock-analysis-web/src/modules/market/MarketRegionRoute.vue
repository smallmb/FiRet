<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import MarketChinaPage from './MarketChinaPage.vue'
import MarketHongKongPage from './MarketHongKongPage.vue'

const route = useRoute()
const market = computed(() => route.query.market === 'HKEX' ? 'HKEX' : 'CN')
const pageComponent = computed(() => market.value === 'HKEX' ? MarketHongKongPage : MarketChinaPage)
</script>

<template>
  <component :is="pageComponent" :key="market" />
</template>
