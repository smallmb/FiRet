import { newsRoutes } from '../modules/news/news-routes'
import type { RouteRecordRaw } from 'vue-router'
import { marketSiteRoutes } from '../modules/market/site/market-site-routes'
import { economyRoutes } from '../modules/economy/economy-routes'

// 运行与测试共用业务路由，所有页面均由 Vue 加载。
export const routes: RouteRecordRaw[] = [
    ...marketSiteRoutes.filter(record => !['native-home','native-china-market'].includes(String(record.name))),
    { path: '/screener', alias: ['/screener/', '/screener/index.html'], name: 'native-screener', component: () => import('../modules/market/StockScreenerPage.vue') },
    { path: '/', alias: ['/snapshot-home.html','/index.html'], name: 'native-home', component: () => import('../pages/home/HomePage.vue') },
    {
      path: '/markets/china/',
      alias: '/markets/china/index.html',
      name: 'market-china-region',
      component: () => import('../modules/market/MarketRegionRoute.vue'),
    },
    // 指数行情整组由 Vue 直接管理数据列、排序、地区导航和请求生命周期。
    {
      path: '/markets/indices/quotes-:region(cn|hk)/',
      name: 'index-quotes',
      component: () => import('../modules/market/IndexQuotesPage.vue'),
    },
    { path: '/markets/indices/quotes-major/', alias: ['/markets/indices/quotes-all/', '/markets/indices/', '/markets/indices/index.html'], redirect: to => ({ path: to.query.market === 'HKEX' ? '/markets/indices/quotes-hk/' : '/markets/indices/quotes-cn/', query: to.query }) },
    ...newsRoutes,
    // 股票排行与筛选共享后端分页接口。
    {
      path: '/stocks/movers/:rank(all-stocks|gainers|losers|large-cap|small-cap|largest-employers|high-dividend|highest-net-income|highest-cash|highest-profit-per-employee|highest-revenue-per-employee|volume|unusual-volume|most-volatile|high-beta|best-performing|highest-revenue|most-expensive|penny-stocks|overbought|oversold|ath|atl|52wk-high|52wk-low)?',
      alias: ['/markets/stocks-china/market-movers-:rank(all-stocks|gainers|losers|large-cap|small-cap|largest-employers|high-dividend|highest-net-income|highest-cash|highest-profit-per-employee|highest-revenue-per-employee|volume|unusual-volume|most-volatile|high-beta|best-performing|highest-revenue|most-expensive|penny-stocks|overbought|oversold|ath|atl|52wk-high|52wk-low)?/', '/markets/stocks-china/market-movers-:rank(all-stocks|gainers|losers|large-cap|small-cap|largest-employers|high-dividend|highest-net-income|highest-cash|highest-profit-per-employee|highest-revenue-per-employee|volume|unusual-volume|most-volatile|high-beta|best-performing|highest-revenue|most-expensive|penny-stocks|overbought|oversold|ath|atl|52wk-high|52wk-low)?/index.html'],
      name: 'stock-screener',
      component: () => import('../modules/market/StockScreenerPage.vue'),
    },
    // 只切换市场榜单进入的股票图表，保留旧图表和其他品种的入口。
    { path: '/chart/', alias: '/chart/index.html', name: 'chart-entry', component: () => import('../modules/charts/ChartEntry.vue') },
    // 证券详情和子页签统一走 Vue，宏观指标沿用独立详情组件。
    ...economyRoutes,
    {
      path: '/symbols/:symbol/:tab([a-zA-Z0-9-]+)?',
      alias: '/symbols/:symbol/:tab([a-zA-Z0-9-]+)?/index.html',
      name: 'symbol-detail', component: () => import('../modules/instruments/detail/SymbolRoute.vue'),
    },
    {
      path:'/symbol-detail.html',
      redirect: to => {
        const { symbol, tab, ...query } = to.query
        const slug = String(symbol || query.index_symbol || '').replace(':','-')
        if(!/^[a-z0-9._!-]+$/i.test(slug))return '/404.html'
        const suffix = typeof tab==='string' && /^[a-z0-9-]+$/i.test(tab) ? tab+'/' : ''
        return { path:'/symbols/'+slug+'/'+suffix, query }
      },
    },
    { path: '/settings', name: 'data-source-settings', component: () => import('../modules/settings/DataSourceSettings.vue') },
    // 旧市场地址保留跳转，继续识别收藏链接里的香港地区参数。
    {
      path: '/markets',
      alias: '/markets/index.html',
      redirect: to => ({ path: '/markets/china/', query: to.query, hash: to.hash }),
    },
    { path: '/404.html', name: 'not-found', component: () => import('../pages/NotFoundPage.vue') },
    { path: '/:pathMatch(.*)*', redirect: '/404.html' },
  ]
