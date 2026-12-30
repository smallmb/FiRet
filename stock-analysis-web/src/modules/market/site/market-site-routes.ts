import type { RouteRecordRaw } from 'vue-router'

// 原地址和 index.html 别名同时直达原生组件，顶部应用外壳保持挂载。
export const marketSiteRoutes: RouteRecordRaw[] = [
  { path:'/', alias:['/index.html','/snapshot-home.html'], name:'native-home', component:()=>import('../../home/HomePage.vue') },
  { path:'/markets/china/', alias:'/markets/china/index.html', name:'native-china-market', component:()=>import('../MarketRegionRoute.vue') },
  { path:'/markets/stocks-china/', alias:'/markets/stocks-china/index.html', name:'native-stocks-overview', component:()=>import('./MarketOverviewPage.vue') },
  { path:'/markets/stocks-china/market-movers-active/', alias:'/markets/stocks-china/market-movers-active/index.html', name:'native-active-stocks', component:()=>import('./MarketDirectoryPage.vue') },
  { path:'/markets/stocks-china/sectorandindustry-:kind(sector|industry)/:slug?/', alias:'/markets/stocks-china/sectorandindustry-:kind(sector|industry)/:slug?/index.html', name:'native-market-taxonomy', component:()=>import('./MarketDirectoryPage.vue') },
]
export default marketSiteRoutes
