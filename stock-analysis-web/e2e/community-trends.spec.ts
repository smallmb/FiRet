import { expect, test } from './fixtures'

test('社区趋势显示可见报价，自动更新并支持横向浏览和股票详情', async ({ page }) => {
  await page.setViewportSize({ width: 1600, height: 1000 })
  await page.clock.install({ time: new Date('2026-11-11T14:30:00+08:00') })
  let price = 82.21
  // 固定名单只用于回归，检查原版加载状态结束后报价区域确实可见。
  await page.route('**/api/v1/market/community-trends**', route => route.fulfill({
    json: { provider: '测试行情', data_mode: 'live', data: {
      list_source: 'TradingView 社区趋势', list_as_of: '2026-11-11T14:30:00+08:00',
      items: Array.from({ length: 10 }, (_, index) => ({
        symbol: index === 0 ? 'SZSE:002594' : 'SSE:60000' + index,
        name: index === 0 ? '比亚迪' : '样本股票' + index,
        price: index === 0 ? price : 10,
        change_percent: index === 0 ? -2.64 : 1.23,
        currency: 'CNY', market_status: 'open',
        logo_url: '/assets/market-region-empty.svg',
      })),
    } },
  }))
  await page.goto('/#/markets/china/')
  const frame = page.locator('[data-native-page]:not(.preparing)')
  const widget = frame.locator('[data-an-widget-id="trend-symbols"]')
  const cards = widget.locator('[data-symbol]')
  await expect(cards).toHaveCount(10)
  const first = cards.first()
  await expect(first.locator('.js-symbol-last')).toBeVisible()
  await expect(first.locator('.js-symbol-last')).toHaveText('82.21')
  await expect(first.locator('.js-symbol-currency')).toHaveText('CNY')
  await expect(first.locator('.js-symbol-change-pt')).toHaveCSS('color', 'rgb(8, 153, 129)')
  await expect(cards.nth(1).locator('.js-symbol-change-pt')).toHaveCSS('color', 'rgb(242, 54, 69)')
  await first.hover()
  await expect(first.locator('.container-Nw17R6N6')).toHaveCSS('background-color', 'rgb(242, 242, 242)')
  price = 83.15
  await page.clock.fastForward(3100)
  await expect(first.locator('.js-symbol-last')).toHaveText('83.15')
  await widget.locator('.rightScrollButton-COWSdxt7 button').click()
  await expect.poll(() => widget.locator('.items-COWSdxt7').evaluate(node => node.scrollLeft)).toBeGreaterThan(100)
  await first.locator('a').click()
  await expect(page).toHaveURL('http://127.0.0.1:5174/#/symbols/SZSE-002594/')
})
