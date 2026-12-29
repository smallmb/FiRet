import { expect, test } from './fixtures'

// 固定接口样本只用于验证结构和交互，避免实时排行变化影响组件尺寸检查。
test.beforeEach(async ({ page }) => {
  await page.clock.install({ time: new Date('2026-11-06T14:04:00+08:00') })
  await page.route('**/api/v1/market/intraday/stream?**', route => route.abort())
  await page.route('**/api/v1/market/macro', route => route.fulfill({ json: { data: [] } }))
  await page.route('**/api/v1/stocks/quotes?**', route => {
    const symbols = new URL(route.request().url()).searchParams.get('symbols')!.split(',')
    return route.fulfill({ json: { provider: '本地测试数据库', data_mode: 'live', data: { items: symbols.map(symbol => ({ symbol, price: 10.25, change_percent: 1.25, currency: symbol.startsWith('HKEX') ? 'HKD' : 'CNY' })) } } })
  })
  await page.route('**/api/v1/market/movers?**', route => {
    const market = new URL(route.request().url()).searchParams.get('market')
    const items = Array.from({ length: 6 }, (_, index) => ({ symbol: market === 'HKEX' ? `HKEX:00${100 + index}` : `SSE:60000${index}`, code: market === 'HKEX' ? `00${100 + index}` : `60000${index}`, name: `样本股票${index + 1}`, price: 10.25, change_percent: 1.25, currency: market === 'HKEX' ? 'HKD' : 'CNY' }))
    return route.fulfill({ json: { provider: '本地测试数据库', data_mode: 'live', data: { gainers: items, losers: items.map(item => ({ ...item, change_percent: -1.25 })), active: items } } })
  })
  await page.route(/\/api\/v1\/stocks\/[^/]+\/bars\?/, route => route.fulfill({ json: {
    provider: '本地测试数据库', data_mode: 'live', data: { timezone: 'Asia/Shanghai', bars: [
      { time: '2026-11-06T09:31:00+08:00', open: 10, high: 11, low: 9, close: 10 },
      { time: '2026-11-06T09:32:00+08:00', open: 10, high: 11, low: 9, close: 10.25 },
    ] },
  } }))
})

test('桌面指数摘要、原生涨跌榜和财报卡片使用来源组件', async ({ page }) => {
  await page.setViewportSize({ width: 2140, height: 1081 })
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/#/markets/')
  const frame = page.locator('[data-native-page]:not(.preparing)')
  const index = frame.locator('#indices-market-summary')
  const gainers = frame.locator('[data-an-widget-id="volume-leaders"]')
  await expect(gainers.locator('[data-symbol]')).toHaveCount(6)
  await gainers.locator('[data-symbol]').first().scrollIntoViewIfNeeded()
  await page.screenshot({ path: test.info().outputPath('market-components-first.png') })
  const pageWidth = await frame.locator('.page-document').evaluate(element => element.clientWidth)
  expect(Math.abs((await index.boundingBox())!.width - (pageWidth - 260))).toBeLessThanOrEqual(15)
  expect(Math.abs((await index.boundingBox())!.height - 500)).toBeLessThan(2)
  await expect(index.locator('.market-index-plot')).toHaveCSS('height', '320px')
  const card = index.locator('.market-index-card').first()
  expect(Math.abs((await card.boundingBox())!.width - 286.7)).toBeLessThan(3)
  await expect(card.locator('.showDesktop-lvPkGYkk img')).toHaveCSS('width', '36px')
  await expect(card.locator('[data-qa-id="ticker-card-header-title"]')).toHaveCSS('font-size', '16px')
  await expect(index.getByRole('button', { name: '1年', exact: true })).toHaveCSS('height', '40px')
  await expect(index.locator('[data-style="area"]')).toHaveCSS('height', '34px')
  expect(Math.abs((await gainers.boundingBox())!.height - 330)).toBeLessThan(3)
  const row = gainers.locator('[data-symbol]').first()
  await row.hover()
  await expect(row).toHaveCSS('background-color', 'rgb(242, 242, 242)')
  await expect(row.locator('.js-symbol-currency')).toHaveText('CNY')
  await expect(row.locator('.js-symbol-change-pt')).toHaveText('+1.25%')
  const earnings = frame.locator('[data-an-widget-id="stocks-upcoming-earnings"]')
  await expect(earnings.locator('.card-Odr0Pz6u')).toHaveCount(8)
  await expect(earnings.locator('.logo-Odr0Pz6u').first()).toHaveCSS('width', '36px')
  await expect(earnings.locator('.logo-Odr0Pz6u').first()).toHaveCSS('height', '36px')
  await page.screenshot({ path: test.info().outputPath('market-components-rankings.png') })
  const economy = frame.locator('#world-economy-market-summary')
  await expect(economy.locator('.market-index-ranges button')).toHaveText(['1年', '5年', '10年', '全部'])
  expect(Math.abs((await economy.boundingBox())!.height - 500)).toBeLessThan(2)
  await expect(economy.locator('.js-symbol-last').first()).toHaveText('—')
  await expect(economy.getByText('暂时没有已保存的中国宏观经济数据')).toBeVisible()
  const economyGdp = frame.locator('[data-an-widget-id="economy-gdp"]')
  await expect(economyGdp).toBeVisible()
  await expect(economyGdp.locator('.animated-hct2yJvK')).toHaveCount(0)
  await economyGdp.scrollIntoViewIfNeeded()
  await page.screenshot({ path: test.info().outputPath('market-components-economy.png') })
  await frame.locator('.page-document').evaluate(node => { node.dataset.theme = 'dark'; node.classList.add('theme-dark'); node.classList.remove('theme-light') })
  await row.hover()
  await expect(row).toHaveCSS('background-color', 'rgb(34, 34, 34)')
  expect(errors).toEqual([])
})

test('香港涨跌排行读取香港标的和港币报价', async ({ page }) => {
  await page.goto('/#/markets/china/?market=HKEX')
  const frame = page.locator('[data-native-page]:not(.preparing)')
  const gainers = frame.locator('[data-an-widget-id="market-movers-gainers"] [data-symbol]')
  await expect(gainers).toHaveCount(6)
  await expect(gainers.first()).toHaveAttribute('data-symbol', 'HKEX:00100')
  await expect(gainers.first().locator('.js-symbol-currency')).toHaveText('HKD')
})
