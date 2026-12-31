import { expect, test } from './fixtures'

test('全部业务地址都由 Vue 应用入口接管', async ({ request }) => {
  // 模板不再直接发布，旧目录地址均应返回同一个 Vue 应用入口。
  const manifest = await request.get('/replica-routes.json')
  const routes: string[] = await manifest.json()
  for (const route of routes) {
    const response = await request.get(route)
    expect(response.status(), route).toBe(200)
    const html = await response.text()
    expect(html, route).toMatch(/<title[\s>]/)
    expect(html, route).toContain('src="/src/main.ts"')
  }
})

test('动态证券使用共用股票模板并保留页签路由', async ({ page }) => {
  // 等待浏览器真实请求后端的报价接口，并以响应中的名称核对页面展示。
  const waitForStockQuote = () => page.waitForResponse(response => {
    const url = new URL(response.url())
    return response.request().method() === 'GET'
      && decodeURIComponent(url.pathname) === '/api/v1/stocks/SSE:601398'
  })
  const readBackendName = async (responsePromise: ReturnType<typeof waitForStockQuote>) => {
    const response = await responsePromise
    expect(response.ok()).toBeTruthy()
    const payload = await response.json()
    const name = payload.data?.profile?.name
    expect(name).toBeTruthy()
    return name as string
  }

  const firstQuote = waitForStockQuote()
  await page.goto('/symbols/SSE-601398/')
  const firstBackendName = await readBackendName(firstQuote)
  const frame = page.locator('[data-native-page]:not(.preparing)')
  const symbolTitle = frame.locator('.js-symbol-page-header-root :is(h1, h2)')
  await expect(symbolTitle).toHaveText(firstBackendName)
  await page.goto('/symbols/SSE-601398/technicals/')
  await expect(page).toHaveURL(/\/symbols\/SSE-601398\/technicals\/?$/)
  await expect(symbolTitle).toHaveText(firstBackendName)
  const reloadQuote = waitForStockQuote()
  await page.reload()
  const reloadBackendName = await readBackendName(reloadQuote)
  await expect(symbolTitle).toHaveText(reloadBackendName)
  await page.goto('/symbols/SSE-601398/')
  await expect(page).toHaveURL(/\/symbols\/SSE-601398\/?$/)
})

test('旧 Hash 链接自动重定向至干净 History 路径', async ({ page }) => {
  await page.goto('/#/symbols/SSE-601398/')
  await expect(page).toHaveURL(/\/symbols\/SSE-601398\/?$/)
  expect(new URL(page.url()).hash).toBe('')
})

test('下线入口不再出现在主导航，删除路由进入 404', async ({ page }) => {
  await page.goto('/')
  const frame = page.locator('[data-native-page]:not(.preparing)')
  await expect(page.locator('.tv-header__main-menu-item > a')).toHaveText(['市场', '股票', '新闻'])
  await expect(frame.locator('a[href="/lightweight-charts/"]')).toHaveCount(0)
  await page.goto('/options/')
  await expect(frame.locator('h1')).toHaveText('页面内容暂不可用')
})
