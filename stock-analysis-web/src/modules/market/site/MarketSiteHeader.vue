<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import StockSectionHeader from './StockSectionHeader.vue'

const props = defineProps<{ title: string; stocks?: boolean }>()
const route = useRoute()
const market = computed<'CN' | 'HKEX'>(() => (route.query.market === 'HKEX' ? 'HKEX' : 'CN'))
const section = computed(() => (route.path.startsWith('/stocks/movers') ? 'movers' : 'sectors'))
</script>
<template>
  <StockSectionHeader
    v-if="stocks"
    :market="market"
    :section="section"
    :title="props.title"
    :breadcrumb-tail="props.title"
  />
  <header v-else class="market-page-header">
    <RouterLink to="/markets/china/" class="market-category">市场</RouterLink>
    <h1>{{ props.title }}</h1>
  </header>
</template>
<style scoped>
.market-page-header{padding:calc(var(--site-header-height,64px) + 32px) 0 48px;text-align:center}
.market-category{font-size:24px;line-height:28px;font-weight:600;color:inherit}
h1{font-size:56px;line-height:64px;letter-spacing:-0.02em;font-weight:600;margin:16px 0 0}
</style>
