<script setup lang="ts">
import { computed, ref, onMounted, onBeforeUnmount } from 'vue'
import '../../../styles/typography.css'
import '../site/market-china-major-indices.css'
import SiteFooter from '../../../layout/SiteFooter.vue'
import SectionLink from '../../../components/ui/SectionLink.vue'
import MarketSectionTabs from '../MarketSectionTabs.vue'
import MarketRegionSelector from '../site/MarketRegionSelector.vue'
import MarketChinaMajorIndices from '../site/MarketChinaMajorIndices.vue'
import RegionStocks from './RegionStocks.vue'
import RegionEconomy from './RegionEconomy.vue'
import { useRegion } from './useRegion'
import type { Region } from './api'

const props = defineProps<{ market: Region }>()
const store = useRegion(props.market)
const hk = props.market === 'HKEX'
const stocksName = hk ? '中国香港股票' : '中国股票'
const summary = ref<HTMLElement>(), stocks = ref<HTMLElement>(), economy = ref<HTMLElement>()
const sections = computed(() => [
  { id: 'market-summary', title: '主要指数', element: summary.value ?? null },
  { id: 'stocks', title: stocksName, element: stocks.value ?? null },
  { id: 'economy', title: '中国经济', element: economy.value ?? null },
])
// 图表复用站点主题，切换时不重建路由。
const theme = ref(document.documentElement.dataset.theme)
const observer = new MutationObserver(() => { theme.value = document.documentElement.dataset.theme })
onMounted(() => {
  document.title = (hk ? '中国香港' : '中国大陆') + '市场 — FiReT'
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
})
onBeforeUnmount(() => observer.disconnect())
</script>
<template>
  <main class="region-view page-document mx-auto max-w-[2000px] bg-surface px-4 pt-[calc(var(--site-header-height,64px)+24px)] pb-24 font-sans text-ink tabular-nums md:px-8 xl:px-10" :data-theme="theme">
    <MarketRegionSelector :market="market"/>
    <MarketSectionTabs :sections="sections"/>
    <div class="grid min-w-0 grid-cols-1 gap-12 md:gap-16">
      <section id="market-summary" ref="summary" class="min-w-0 text-subtle md:pb-2">
        <SectionLink title="主要指数" :to="hk ? '/markets/indices/quotes-hk/' : '/markets/indices/quotes-cn/'"/>
        <div class="mt-4"><MarketChinaMajorIndices :market="market"/></div>
      </section>
      <section id="stocks" ref="stocks" class="min-w-0 text-subtle">
        <SectionLink :title="stocksName" :to="{path:'/markets/stocks-china/market-movers-all-stocks/',query:hk?{market}:{} }"/>
        <RegionStocks :market="market" :store="store"/>
      </section>
      <section id="economy" ref="economy" class="min-w-0">
        <SectionLink title="中国经济" to="/markets/world-economy/countries/china/"/>
        <RegionEconomy :market="market" :query="store.macro"/>
      </section>
    </div>
  </main>
  <SiteFooter/>
</template>
