import { expect, test } from './fixtures'
import type { Page } from '@playwright/test'

const symbol = 'SZSE:002594'
const routePrefix = '/api/v1/stocks/'

function monthlyBars() {
  return Array.from({ length: 36 }, (_, index) => {
    const year = 2023 + Math.floor(index / 12)
    const month = index % 12 + 1
    const time = month === 12 ? `${year}-12-31` : `${year}-${String(month).padStart(2, '0')}-28`
    const open = 50 + index
    return { time, open, high: open + 2, low: open - 1, close: open + 1, volume: 1000, currency: 'CNY' }
  })
}

async function mockStockApis(page: Page) {
  const periods = [
    { period: '2023-12-31', report_types: ['annual_ytd'], cumulative_ytd: false, metrics: { revenue: { value: 500_000_000_000 }, net_profit: { value: 25_000_000_000 }, eps_basic: { value: 3.2 } } },
    { period: '2024-12-31', report_types: ['annual_ytd'], cumulative_ytd: false, metrics: { revenue: { value: 600_000_000_000 }, net_profit: { value: 30_000_000_000 }, eps_basic: { value: 4.1 } } },
  ]
  await page.route('**/api/v1/stocks/**', async (route) => {
    const requestUrl = new URL(route.request().url())
    const path = decodeURIComponent(requestUrl.pathname)
    const base = `${routePrefix}${symbol}`
    let payload: Record<string, unknown> = { data_mode: 'unavailable', data: {} }
    if (path === '/api/v1/stocks/quotes') payload = { data_mode: 'stored', data: { items: [] } }
    else if (path === base) payload = { data_mode: 'delayed', provider: '本地测试数据库', as_of: '2026-11-24T10:00:00+08:00', data: { profile: { name: '比亚迪股份有限公司' }, quote: { price: 80, change: 1, change_percent: 1.25, delay_minutes: 15, market_status: 'closed' } } }
    else if (path === `${base}/logo`) payload = { data_mode: 'stored', data: { logo_url: null } }
    else if (path === `${base}/fundamentals`) payload = { symbol, data_mode: 'stored', profile: { legal_name: '比亚迪股份有限公司', founded_on: '2002-06-11', employee_count: 90000, website: 'www.bydglobal.com', industry: '汽车制造业' }, valuation: { trade_date: '2026-11-20', market_cap: 800_000_000_000, pe_ttm: 20.5, dividend_yield_percent: 0.8, currency: 'CNY' } }
    else if (path === `${base}/financial-trends`) payload = { symbol, data_mode: 'stored', periods }
    else if (path === `${base}/financials`) payload = { symbol, data_mode: 'stored', reports: [], count: 0 }
    else if (path === `${base}/risk-statistics`) payload = { symbol, data_mode: 'unavailable' }
    else if (path === `${base}/listing`) payload = { symbol, data_mode: 'unavailable', listing: null }
    else if (path === `${base}/dividends`) payload = { symbol, data_mode: 'unavailable', items: [], count: 0 }
    else if (path === `${base}/valuation-history`) payload = { symbol, data_mode: 'stored', count: 3, items: ['2026-11-18', '2026-11-19', '2026-11-20'].map((trade_date, index) => ({ trade_date, pe_ttm: 18 + index })) }
    else if (path === `${base}/news`) payload = { symbol, name: '比亚迪', total: 1, page: 1, page_size: 20, has_more: false, data_mode: 'stored', items: [{ id: 'rss-9001', title: '本地关联新闻测试标题', publisher: '本地测试新闻源', published_at: '2026-11-24T09:00:00+08:00', summary: '本地保存的关联新闻摘要。', url: 'https://example.com/news', symbols: [{ code: symbol, name: '比亚迪' }] }] }
    else if (path.endsWith('/technical-rating')) payload = { symbol, interval: '1D', data_mode: 'stored', rating: { as_of: '2026-11-20', interval: '1D', adjust_mode: 'none', oscillator_buy: 3, oscillator_neutral: 1, oscillator_sell: 2, ma_buy: 5, ma_neutral: 1, ma_sell: 1, overall_buy: 8, overall_neutral: 2, overall_sell: 3, overall_score: 0.384615, calculation_version: 'test', calculated_at: '2026-11-20T16:00:00+08:00' } }
    else if (path.endsWith('/indicators')) payload = { symbol, interval: '1D', as_of: '2026-11-20', data_mode: 'stored', items: [{ as_of: '2026-11-20', interval: '1D', adjust_mode: 'none', indicator_code: 'EMA10', value: 81.25, signal: 1, calculation_version: 'test' }] }
    else if (path.endsWith('/bars')) payload = { data_mode: 'stored', data: { symbol, interval: '1D', adjust: 'none', bars: monthlyBars(), previous_close: 78, provider: '本地测试数据库' } }
    await route.fulfill({ json: payload })
  })
}

test('个股副页连接已保存数据，缺少来源的区块保持空态', async ({ page }) => {
  await mockStockApis(page)
  const frame = page.locator('[data-native-page]:not(.preparing)')

  await page.goto(`/#/symbols/SZSE-002594/?stock_symbol=SZSE-002594`)
  await expect(frame.locator('[data-an-widget-id="etf-ownership"]')).toHaveCount(0)
  await expect(frame.locator('[data-an-widget-id="symbol-faq-widget-id"]')).toHaveCount(0)

  await page.goto(`/#/symbols/SZSE-002594/financials-overview/?stock_symbol=SZSE-002594`)
  await expect(frame.locator('.item-DSGAe20x').filter({ hasText: '市值' })).toContainText('800.00 B CNY')
  await expect(frame.locator('.summary-i_XROm8G')).toContainText('本地已保存财务数据')
  await expect.poll(() => frame.locator('.chart-lEfwgULl canvas').count()).toBeGreaterThan(0)
  await expect.poll(() => frame.locator('.local-financial-source-chart canvas').count()).toBeGreaterThan(0)

  await page.goto(`/#/symbols/SZSE-002594/news/?stock_symbol=SZSE-002594`)
  await expect(frame.locator('.local-stock-news')).toContainText('本地关联新闻测试标题')

  await page.goto(`/#/symbols/SZSE-002594/technicals/?stock_symbol=SZSE-002594`)
  await expect(frame.locator('.local-rating-status')).toContainText('综合评分')
  await expect(frame.locator('.stock-tab-empty-gauge')).toHaveCount(0)
  await expect(frame.locator('table').filter({ hasText: 'EMA10' })).toContainText('81.25')

  await page.goto(`/#/symbols/SZSE-002594/seasonals/?stock_symbol=SZSE-002594`)
  await expect.poll(() => frame.locator('.chart-xRo2lT9E canvas').count()).toBeGreaterThan(0)

  await page.goto(`/#/symbols/SZSE-002594/documents/?stock_symbol=SZSE-002594`)
  await expect(frame.locator('[data-qa-id="symbol-page-tab-filings-content"]')).toContainText('暂无申报文件')
  await expect(frame.locator('[data-qa-id="symbol-page-tab-filings-content"]')).not.toContainText('比亚迪')
})
