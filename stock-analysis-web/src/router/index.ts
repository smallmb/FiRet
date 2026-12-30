import { routes } from './routes'
import { createRouter, createWebHistory } from 'vue-router'
import { isRemovedMarketRoute } from '../pages/removed-markets'
import { isRemovedIndexRoute } from '../modules/market/index-scope'
import { detailIdentity } from '../modules/instruments/detail/identity'

// 兼容旧哈希收藏（/#/xxx）与历史 /index.html 入口，无感跳转到规范 History URL。
if (location.pathname === '/' && location.hash.startsWith('#/')) {
  history.replaceState(history.state, '', location.hash.slice(1))
} else if (location.pathname === '/index.html') {
  history.replaceState(history.state, '', '/' + location.search + location.hash)
} else if (location.pathname.endsWith('/index.html')) {
  history.replaceState(history.state, '', location.pathname.replace(/\/index\.html$/, '/') + location.search + location.hash)
}

export const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: (to, from, savedPosition) => {
    if (savedPosition) return savedPosition
    if (to.name === 'market-china-region' && to.hash === '#stocks') return { el: '#stocks', top: 157 }
    if (to.name === 'news-overview' && to.hash) return { el: to.hash, top: 157 }
    // 新闻分类按钮只更新筛选条件，保持当前分区的滚动位置。
    if (to.path === from.path && (to.name === 'news-overview' || to.name === 'market-news'
      || (to.name === 'symbol-detail' && to.params.tab === 'news' && to.query.page === from.query.page))) return false
    // 同页筛选保留滚动。概览底部进入独立栏目时确保标题和首行数据可见。
    if (to.name === 'symbol-detail' && from.name === to.name && to.path === from.path
      && to.query.index_symbol === from.query.index_symbol && to.query.article === from.query.article) return false
    return { top: 0 }
  },
  routes,
})

// 先处理已停用的市场及品种，再兼容旧链接的证券参数。
router.beforeEach((to) => {
  if (isRemovedMarketRoute(to.path, to.query)) return { path: '/404.html', replace: true }
  // 旧新闻收藏可能携带已停用的市场筛选，保留其余筛选条件。
  if (((to.path === '/news' || to.path.startsWith('/news/')) || to.path.startsWith('/news-flow/')) && typeof to.query.market === 'string') {
    const markets = to.query.market.split(',')
      const retained = markets.filter(value => !['forex', 'currencies', 'futures', 'crypto'].includes(value.toLowerCase()))
    if (retained.length !== markets.length) {
      const query = { ...to.query }
      if (retained.length) query.market = retained.join(',')
      else delete query.market
      return { path: to.path, query, hash: to.hash, replace: true }
    }
  }
  if (isRemovedIndexRoute(to.path, to.query)) return { path: '/404.html', replace: true }
  // 观点功能及独立内容已删除，历史收藏统一显示内容不可用。
  if (/(?:^|\/)ideas(?:\/|$)/i.test(to.path)) return { path: '/404.html', replace: true }
  // 证券子页签使用通用路由，旧股票社区链接不能误显示为概览。
  if (to.name === 'symbol-detail' && /^(minds|community)$/i.test(String(to.params.tab))) {
    const security = detailIdentity(String(to.params.symbol), to.query)
    if (security.kind === 'stock' || /^(NASDAQ|NYSE):/.test(security.symbol))
      return { path: '/404.html', replace: true }
  }
  // 旧股票目录通过别名匹配，随后恢复规范路径，后续筛选也使用短地址。
  if (['native-stocks-overview','native-active-stocks','native-market-sectors','native-market-industries','stock-screener','native-screener','news-overview','symbol-detail','data-source-settings'].includes(String(to.name))) {
    const params = { ...to.params }
    if (to.name === 'stock-screener' && params.rank === 'all-stocks') delete params.rank
    const canonical = router.resolve({ name: to.name!, params }).path.replace(/\/$/, '')
    if (to.path !== canonical) return { path: canonical, query: to.query, hash: to.hash, replace: true }
  }
  // 老链接通过查询参数借用其他证券路径，先恢复真实标识，再进入详情组件。
  if (to.path.startsWith('/symbols/')) {
    const { stock_symbol, macro_symbol, ...query } = to.query
    const code = String(macro_symbol || stock_symbol || '').replace(':','-').toUpperCase()
    if (/^(?:(?:SSE|SZSE|BSE)-\d{6}|HKEX-\d{1,5}|ECONOMICS-[A-Z0-9]+)$/.test(code))
      return { path:to.path.replace(/^\/symbols\/[^/]+/,'/symbols/'+code), query, hash:to.hash, replace:true }
  }
})
