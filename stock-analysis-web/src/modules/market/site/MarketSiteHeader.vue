<script setup lang="ts">
import { ChevronDown } from '@lucide/vue'
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { DropdownMenuContent, DropdownMenuItem, DropdownMenuPortal, DropdownMenuRoot, DropdownMenuTrigger } from 'reka-ui'

const props = defineProps<{ title: string; stocks?: boolean }>()
const route = useRoute()
const market = computed<'CN' | 'HKEX'>(() => route.query.market === 'HKEX' ? 'HKEX' : 'CN')
const query = computed(() => market.value === 'HKEX' ? { market: 'HKEX' } : {})

const regions = {
  CN: { title: '中国股票', region: '中国', flag: '/assets/7303ab24661c5848-CN.svg' },
  HKEX: { title: '中国香港股票', region: '中国香港', flag: '/assets/hong-kong-flag.svg' },
} as const

// 与 OverviewHeader 保持完全一致的双下拉页头结构，取消手写下划线导航条。
const sections = computed(() => {
  const q = query.value
  const items = [
    { key: 'overview', label: '概览', to: { path: '/markets/stocks-china/', query: q }, active: route.path === '/markets/stocks-china/' },
    { key: 'movers', label: market.value === 'HKEX' ? '活跃行情' : '行情', to: { path: market.value === 'HKEX' ? '/markets/stocks-china/market-movers-active/' : '/markets/stocks-china/market-movers-all-stocks/', query: q }, active: route.path.includes('market-movers') },
    { key: 'sectors', label: '板块', to: { path: '/markets/stocks-china/sectorandindustry-sector/', query: q }, active: route.path.includes('sectorandindustry-sector') },
    { key: 'industries', label: '行业', to: { path: '/markets/stocks-china/sectorandindustry-industry/', query: q }, active: route.path.includes('sectorandindustry-industry') },
    { key: 'screener', label: '股票筛选器', to: { path: '/screener/', query: q }, active: route.path.startsWith('/screener') },
  ]
  return market.value === 'HKEX' ? items.filter(item => !['sectors', 'industries'].includes(item.key)) : items
})

function regionTarget(key: 'CN' | 'HKEX') {
  const nextQuery = { ...route.query }
  delete nextQuery.offset
  if (key === 'HKEX') nextQuery.market = 'HKEX'
  else delete nextQuery.market
  return { path: route.path, query: nextQuery }
}
</script>
<template>
  <header class="market-page-header">
    <nav v-if="stocks" class="market-breadcrumbs" aria-label="面包屑导航">
      <RouterLink to="/markets/">市场</RouterLink><span>/</span>
      <RouterLink :to="{ path: '/markets/china/', query }">{{ regions[market].region }}</RouterLink><span>/</span>
      <RouterLink :to="{ path: '/markets/stocks-china/', query }">股票</RouterLink><span>/</span>
      <span aria-current="page">{{ props.title }}</span>
    </nav>
    <div class="market-category-row">
      <DropdownMenuRoot v-if="stocks">
        <DropdownMenuTrigger class="market-category-trigger" aria-label="选择股票市场">
          <img :src="regions[market].flag" width="24" height="24" alt="">
          <span>{{ regions[market].title }}</span>
          <ChevronDown :size="18" :stroke-width="3.5" aria-hidden="true" />
        </DropdownMenuTrigger>
        <DropdownMenuPortal>
          <DropdownMenuContent class="firet-overview-menu" :side-offset="6">
            <DropdownMenuItem v-for="(region, key) in regions" :key="key" as-child>
              <RouterLink :to="regionTarget(key)" :aria-current="key === market ? 'page' : undefined">
                <img :src="region.flag" width="20" height="20" alt="">{{ region.title }}
              </RouterLink>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenuPortal>
      </DropdownMenuRoot>
      <RouterLink v-else to="/markets/china/" class="market-category">市场</RouterLink>
    </div>
    <div class="market-mode-row">
      <DropdownMenuRoot v-if="stocks">
        <DropdownMenuTrigger class="market-mode-trigger" aria-label="切换股票页面">
          <h1>{{ props.title }}</h1>
          <ChevronDown :size="38" :stroke-width="3.5" aria-hidden="true" />
        </DropdownMenuTrigger>
        <DropdownMenuPortal>
          <DropdownMenuContent class="firet-overview-menu" :side-offset="8">
            <DropdownMenuItem v-for="item in sections" :key="item.key" as-child>
              <RouterLink :to="item.to" :aria-current="item.active ? 'page' : undefined">{{ item.label }}</RouterLink>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenuPortal>
      </DropdownMenuRoot>
      <h1 v-else>{{ props.title }}</h1>
    </div>
  </header>
</template>
<style scoped>
.market-page-header{padding:calc(var(--site-header-height,64px) + 32px) 0 48px}
.market-breadcrumbs{display:flex;gap:12px;color:var(--color-text-secondary,#787b86);font-size:14px;line-height:18px}
.market-breadcrumbs a{color:inherit}
.market-breadcrumbs a:hover{color:var(--color-text-primary)}
.market-breadcrumbs span:not([aria-current]){opacity:.45}
.market-category-row,.market-mode-row{display:flex;justify-content:center}
.market-category-row{margin:36px 0 12px}
.market-category,.market-category-trigger{display:inline-flex;align-items:center;gap:8px;padding:4px 10px;border:0;border-radius:10px;background:none;font:inherit;font-size:24px;line-height:28px;font-weight:600;color:inherit;cursor:pointer}
.market-category-trigger img{border-radius:50%}
.market-mode-trigger{display:inline-flex;align-items:center;gap:8px;padding:4px 12px;border:0;border-radius:12px;background:none;color:inherit;cursor:pointer}
.market-category-trigger:hover,.market-category-trigger[data-state=open],.market-mode-trigger:hover,.market-mode-trigger[data-state=open]{background:var(--control-hover,#f0f0f0)}
h1{font-size:56px;line-height:64px;letter-spacing:-0.02em;font-weight:600;margin:0}
@media(max-width:600px){h1{font-size:38px;line-height:46px}.market-page-header{padding-top:calc(var(--site-header-height,64px) + 24px)}}
</style>
