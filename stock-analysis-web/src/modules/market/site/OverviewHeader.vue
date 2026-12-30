<script setup lang="ts">
import { ChevronDown } from '@lucide/vue'
import { DropdownMenuRoot, DropdownMenuTrigger, DropdownMenuContent, DropdownMenuItem, DropdownMenuPortal } from 'reka-ui'
import type { Region } from '../region/api'
import { rankPath, sectorPath } from './overview-model'

defineProps<{ market: Region }>()
// 仅展示已支持的市场，选项保留真实路由，支持返回和刷新。
const regions = {
  CN: { title: '中国股票', flag: '/assets/7303ab24661c5848-CN.svg' },
  HKEX: { title: '中国香港股票', flag: '/assets/hong-kong-flag.svg' },
}
const overview = (region: Region) => ({ path: '/markets/stocks-china/', query: region === 'HKEX' ? { market: region } : {} })
</script>
<template>
  <header>
    <nav aria-label="面包屑导航">
      <RouterLink to="/markets/">市场</RouterLink><span>/</span>
      <RouterLink :to="{path:'/markets/china/', query:overview(market).query}">{{ market === 'CN' ? '中国' : '中国香港' }}</RouterLink>
      <span>/</span><span aria-current="page">股票</span>
    </nav>
    <h1>
      <DropdownMenuRoot>
        <DropdownMenuTrigger class="trigger" aria-label="选择股票市场">
          <img :src="regions[market].flag" alt="" width="24" height="24">{{ regions[market].title }}
          <ChevronDown :size="18" :stroke-width="3.5"/>
        </DropdownMenuTrigger>
        <DropdownMenuPortal>
          <DropdownMenuContent class="overview-menu" :side-offset="6">
            <DropdownMenuItem v-for="(region,key) in regions" :key="key" as-child>
              <RouterLink :to="overview(key)" :aria-current="key===market?'page':undefined"><img :src="region.flag" width="20" height="20" alt="">{{ region.title }}</RouterLink>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenuPortal>
      </DropdownMenuRoot>
    </h1>
    <div class="mode">
      <DropdownMenuRoot>
        <DropdownMenuTrigger class="trigger">概览<ChevronDown :size="40" :stroke-width="4"/></DropdownMenuTrigger>
        <DropdownMenuPortal>
          <DropdownMenuContent class="overview-menu" :side-offset="8">
            <DropdownMenuItem as-child><RouterLink :to="overview(market)" aria-current="page">概览</RouterLink></DropdownMenuItem>
            <DropdownMenuItem as-child><RouterLink :to="rankPath(market,market==='CN'?'all-stocks':'active')">{{ market==='HKEX'?'活跃行情':'行情' }}</RouterLink></DropdownMenuItem>
            <DropdownMenuItem v-if="market==='CN'" as-child><RouterLink :to="sectorPath()">板块和行业</RouterLink></DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenuPortal>
      </DropdownMenuRoot>
    </div>
  </header>
</template>
<style scoped>
/* 桌面参考页的两级标题与正文共用同一中心线。 */
header{padding:calc(var(--site-header-height,64px) + 40px) 0 62px}
nav{display:flex;gap:14px;color:var(--region-muted);font-size:14px;line-height:18px}
nav span:not([aria-current]){opacity:.45}
h1,.mode{display:flex;justify-content:center}
header h1{margin:40px 0 12px;font-size:24px;line-height:28px;font-weight:600}
.mode{font-size:56px;line-height:64px;font-weight:600}
.trigger{display:flex;align-items:center;gap:6px;border:0;background:none;padding:0 8px;color:inherit;font:inherit;border-radius:10px}
.trigger img,.overview-menu img{border-radius:50%}
.trigger:hover,.trigger[data-state=open]{background:var(--region-hover)}
.overview-menu{z-index:6010;min-width:184px;padding:6px;background:var(--region-bg);border:1px solid #787b8638;border-radius:12px;box-shadow:0 8px 32px #0002}
.overview-menu a{display:flex;align-items:center;gap:10px;padding:12px 16px;border-radius:7px;color:var(--region-ink);font-size:16px;text-decoration:none;outline:none}
.overview-menu a:is([aria-current],[data-highlighted]){background:var(--region-hover)}
</style>
