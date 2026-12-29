import { expect, it } from 'vitest'
import { normalizePageLink } from './page-address'

it('旧哈希链接转换为当前业务地址，保留查询条件和页内锚点', () => {
  const url = normalizePageLink(new URL('http://localhost/#/symbols/SSE-600036/news/?page=2#article'))
  expect(url.pathname).toBe('/symbols/SSE-600036/news/')
  expect(url.searchParams.get('page')).toBe('2')
  expect(url.hash).toBe('#article')
  const ordinary = new URL('http://localhost/markets/china/?market=HKEX')
  expect(normalizePageLink(ordinary)).toBe(ordinary)
})
