<script setup lang="ts">
import { Check, ChevronDown } from '@lucide/vue'
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import {
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuPortal,
  DropdownMenuRoot,
  DropdownMenuTrigger,
} from 'reka-ui'

export type StockSectionKey = 'overview' | 'movers' | 'sectors'

const props = defineProps<{
  market: 'CN' | 'HKEX'
  section: StockSectionKey
  title?: string
  breadcrumbTail?: string
}>()

const route = useRoute()
const query = computed(() => (props.market === 'HKEX' ? { market: 'HKEX' } : {}))

const regions = {
  CN: { title: '中国股票', region: '中国', flag: '/assets/7303ab24661c5848-CN.svg' },
  HKEX: { title: '中国香港股票', region: '中国香港', flag: '/assets/hong-kong-flag.svg' },
} as const

const defaultTitles: Record<StockSectionKey, string> = {
  overview: '概览',
  movers: '行情',
  sectors: '板块和行业',
}

const heading = computed(() => props.title || defaultTitles[props.section])

// 三个股票栏目共用同一套固定顺序与命名，切换页面时弹层位置、文案和勾选态完全一致。
const sections = computed(() => {
  const q = query.value
  const items = [
    {
      key: 'overview' as const,
      label: '概览',
      to: { path: '/markets/stocks-china/', query: q },
      active: props.section === 'overview',
    },
    {
      key: 'movers' as const,
      label: '行情',
      to: {
        path: props.market === 'HKEX'
          ? '/markets/stocks-china/market-movers-active/'
          : '/markets/stocks-china/market-movers-all-stocks/',
        query: q,
      },
      active: props.section === 'movers',
    },
    {
      key: 'sectors' as const,
      label: '板块和行业',
      to: { path: '/markets/stocks-china/sectorandindustry-sector/', query: q },
      active: props.section === 'sectors',
    },
    {
      key: 'screener' as const,
      label: '股票筛选器',
      to: { path: '/screener/', query: q },
      active: false,
    },
  ]
  return props.market === 'HKEX' ? items.filter(item => item.key !== 'sectors') : items
})

function regionTarget(key: 'CN' | 'HKEX') {
  const nextQuery = { ...route.query }
  delete nextQuery.offset
  if (key === 'HKEX') {
    nextQuery.market = 'HKEX'
    // 港股暂不展示板块目录，切换市场时自动回到港股股票概览页。
    if (props.section === 'sectors') {
      return { path: '/markets/stocks-china/', query: { market: 'HKEX' } }
    }
  } else {
    delete nextQuery.market
  }
  return { path: route.path, query: nextQuery }
}
</script>

<template>
  <header class="stock-section-header">
    <nav class="ssh-breadcrumbs" aria-label="面包屑导航">
      <RouterLink to="/markets/">市场</RouterLink><span>/</span>
      <RouterLink :to="{ path: '/markets/china/', query }">{{ regions[market].region }}</RouterLink><span>/</span>
      <template v-if="breadcrumbTail">
        <RouterLink :to="{ path: '/markets/stocks-china/', query }">股票</RouterLink><span>/</span>
        <span aria-current="page">{{ breadcrumbTail }}</span>
      </template>
      <span v-else aria-current="page">股票</span>
    </nav>

    <div class="ssh-market-row">
      <DropdownMenuRoot>
        <DropdownMenuTrigger class="ssh-market-trigger" aria-label="选择股票市场">
          <img :src="regions[market].flag" width="24" height="24" alt="">
          <span>{{ regions[market].title }}</span>
          <ChevronDown :size="18" :stroke-width="3.5" aria-hidden="true" />
        </DropdownMenuTrigger>
        <DropdownMenuPortal>
          <DropdownMenuContent align="center" :side-offset="6" class="firet-overview-menu">
            <DropdownMenuItem v-for="(region, key) in regions" :key="key" as-child>
              <RouterLink :to="regionTarget(key)" :aria-current="key === market ? 'page' : undefined">
                <img :src="region.flag" width="20" height="20" alt="">
                <span>{{ region.title }}</span>
                <Check v-if="key === market" :size="15" class="firet-select-check" aria-hidden="true" />
              </RouterLink>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenuPortal>
      </DropdownMenuRoot>
    </div>

    <div class="ssh-mode-row">
      <DropdownMenuRoot>
        <DropdownMenuTrigger class="ssh-mode-trigger" aria-label="切换股票页面">
          <h1>{{ heading }}</h1>
          <ChevronDown :size="38" :stroke-width="3.5" aria-hidden="true" />
        </DropdownMenuTrigger>
        <DropdownMenuPortal>
          <DropdownMenuContent align="center" :side-offset="8" class="firet-overview-menu">
            <DropdownMenuItem v-for="item in sections" :key="item.key" as-child>
              <RouterLink :to="item.to" :aria-current="item.active ? 'page' : undefined">
                <span>{{ item.label }}</span>
                <Check v-if="item.active" :size="15" class="firet-select-check" aria-hidden="true" />
              </RouterLink>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenuPortal>
      </DropdownMenuRoot>
    </div>
  </header>
</template>

<style scoped>
.stock-section-header {
  padding: calc(var(--site-header-height, 64px) + 32px) 0 48px;
}

.ssh-breadcrumbs {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  color: var(--color-text-secondary, var(--region-muted, #787b86));
  font-size: 14px;
  line-height: 18px;
}

.ssh-breadcrumbs a {
  color: inherit;
}

.ssh-breadcrumbs a:hover {
  color: var(--color-text-primary, var(--region-ink));
}

.ssh-breadcrumbs span:not([aria-current]) {
  opacity: 0.45;
}

.ssh-market-row,
.ssh-mode-row {
  display: flex;
  justify-content: center;
}

.ssh-market-row {
  margin: 36px 0 12px;
}

.ssh-market-trigger {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 4px 10px;
  border: 0;
  border-radius: 10px;
  background: none;
  color: inherit;
  font: inherit;
  font-size: 24px;
  line-height: 28px;
  font-weight: 600;
  cursor: pointer;
}

.ssh-market-trigger img {
  border-radius: 50%;
}

.ssh-mode-trigger {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 4px 12px;
  border: 0;
  border-radius: 12px;
  background: none;
  color: inherit;
  cursor: pointer;
}

.ssh-market-trigger:hover,
.ssh-market-trigger[data-state="open"],
.ssh-mode-trigger:hover,
.ssh-mode-trigger[data-state="open"] {
  background: var(--control-hover, var(--region-hover, #f0f0f0));
}

h1 {
  margin: 0;
  font-size: 56px;
  line-height: 64px;
  letter-spacing: -0.02em;
  font-weight: 600;
}

@media (max-width: 600px) {
  .stock-section-header {
    padding-top: calc(var(--site-header-height, 64px) + 24px);
    padding-bottom: 32px;
  }
  h1 {
    font-size: 38px;
    line-height: 46px;
  }
}
</style>
