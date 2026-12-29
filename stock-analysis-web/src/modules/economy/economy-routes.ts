import type { RouteRecordRaw } from 'vue-router'
const page = () => import('./EconomyPage.vue')
// 原入口和查询参数继续由同一业务页解释，切换时保留应用顶部导航。
export const economyRoutes: RouteRecordRaw[] = [
  {path:'/markets/world-economy/',alias:'/markets/world-economy/index.html',component:page,meta:{economyView:'overview'}},
  {path:'/markets/world-economy/countries/',alias:'/markets/world-economy/countries/index.html',component:page,meta:{economyView:'countries'}},
  {path:'/markets/world-economy/countries/:country/',alias:'/markets/world-economy/countries/:country/index.html',component:page,meta:{economyView:'country'}},
  {path:'/markets/world-economy/:chart(charts-global-trends|charts-gov-debt-and-budget)/',alias:'/markets/world-economy/:chart(charts-global-trends|charts-gov-debt-and-budget)/index.html',component:page,meta:{economyView:'charts'}},
  {path:'/yield-curves/',alias:'/yield-curves/index.html',component:page,meta:{economyView:'yield'}},
  {path:'/symbols/ECONOMICS-:indicator([A-Za-z0-9]+)/',alias:'/symbols/ECONOMICS-:indicator([A-Za-z0-9]+)/index.html',component:page,meta:{economyView:'indicator'}},
]
export default economyRoutes
