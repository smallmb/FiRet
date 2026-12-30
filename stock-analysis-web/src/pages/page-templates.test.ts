import { expect, it } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { routes } from '../router/routes'
import paths from './native-routes.json'

// 保证历史地址均有业务组件，避免旧模板删除后落入错误页。
const router = createRouter({ history: createMemoryHistory(), routes })
it.each(paths)('兼容地址 %s 应进入 Vue 页面', path => {
  const record = router.resolve(path).matched.at(-1)
  expect(record?.path).not.toContain('pathMatch')
  expect(record?.components?.default || record?.redirect).toBeTruthy()
})

// 每种榜单都保留旧收藏和查询条件，防止添加短路径时遗漏冷门排行。
const ranks = ['all-stocks','gainers','losers','large-cap','small-cap','largest-employers','high-dividend','highest-net-income','highest-cash','highest-profit-per-employee','highest-revenue-per-employee','unusual-volume','most-volatile','high-beta','best-performing','highest-revenue','most-expensive','penny-stocks','overbought','oversold','ath','atl','52wk-high','52wk-low']
it.each(ranks)('榜单 %s 的新旧地址等价', rank => {
  const old = router.resolve('/markets/stocks-china/market-movers-' + rank + '/index.html?market=HKEX')
  const current = router.resolve('/stocks/movers/' + rank + '?market=HKEX')
  expect(old.name).toBe('stock-screener')
  expect(current.name).toBe(old.name)
  expect(current.params).toEqual(old.params)
  expect(current.query).toEqual(old.query)
})
