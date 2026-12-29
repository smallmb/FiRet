<script setup lang="ts">
import { ChevronDown } from '@lucide/vue'
import { computed } from 'vue'
import { useRoute } from 'vue-router'
defineProps<{ title: string; stocks?: boolean }>()
const route = useRoute()
// 保留市场参数，让目录、榜单和下钻保持同一市场。
const query = computed(() => route.query.market === 'HKEX' ? { market: 'HKEX' } : {})
const links = [['概览',''],['全部股票','market-movers-all-stocks/'],['最活跃','market-movers-active/'],['板块','sectorandindustry-sector/'],['行业','sectorandindustry-industry/']]
</script>
<template>
  <header class="market-page-header"><RouterLink to="/markets/china/" class="market-category">{{ stocks ? '中国股票' : '市场' }} <span><ChevronDown :size="20" aria-hidden="true" class="inline-block align-middle" /></span></RouterLink><h1>{{ title }}</h1><nav aria-label="市场页面"><RouterLink v-for="[label,path] in links" :key="path" :to="{path:'/markets/stocks-china/'+path,query}" :class="{selected:route.path === '/markets/stocks-china/'+path}">{{ label }}</RouterLink></nav></header>
</template>
<style scoped>
.market-page-header{padding:calc(var(--site-header-height,64px) + 42px) 0 44px;text-align:center}.market-category{font-size:24px;line-height:28px;font-weight:600;color:inherit;text-decoration:none}.market-category span{font-size:18px;margin-left:8px}h1{font-size:56px;line-height:64px;letter-spacing:-1px;font-weight:600;margin:24px 0 32px}nav{display:flex;justify-content:center;gap:28px;overflow:auto;white-space:nowrap;scrollbar-width:none}nav a{color:inherit;text-decoration:none;font-size:18px;font-weight:500;padding:10px 0;border-bottom:2px solid transparent}nav a.selected{border-color:currentColor}@media(max-width:600px){h1{font-size:40px;line-height:48px}.market-page-header{padding-top:calc(var(--site-header-height,64px) + 32px)}nav{justify-content:flex-start;gap:24px}nav a{font-size:16px}}
</style>
