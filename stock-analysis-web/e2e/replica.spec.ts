import { expect, test } from './fixtures'

// 新闻基础面板不默认选中，进入分类后才显示原有双列变体。
for (const entry of ['/', '/#/markets/china/', '/#/news-flow/']) {
  test(`顶部新闻独立展开双列菜单：${entry}`, async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 })
    await page.goto(entry)
    const replica = page
    const news = replica.locator('.tv-header__main-menu-item > a[data-main-menu-root-track-id="news"]')
    const market = replica.locator('.tv-header__main-menu-item > a[data-main-menu-root-track-id="markets"]')
    const panel = replica.locator('[data-replica-menu="新闻"]')
    const marketPanel = replica.locator('[data-replica-menu="市场"]')

    await expect(page.locator('html')).toHaveAttribute('data-replica-interactions-ready', 'true')
    await news.hover()
    await expect(panel).toBeVisible()
    await expect(panel.locator('.categories-Omz_X2q6 a.menuItem-Omz_X2q6')).toHaveText(['新闻', '新闻流'])
    await expect(panel.locator('.categories-Omz_X2q6 a[href="/news-flow/"] .icon-Omz_X2q6 svg')).toBeVisible()
    await expect(panel.locator('a.active-Omz_X2q6')).toHaveCount(0)
    await expect(panel.locator('.subcategories-Omz_X2q6')).toHaveCount(0)
    await page.screenshot({ path: test.info().outputPath('news-menu-unselected.png') })

    await panel.locator('.categories-Omz_X2q6 a').first().hover()
    await expect(panel.locator('.subcategories-Omz_X2q6')).toBeVisible()
    await expect(panel.locator('.categories-Omz_X2q6 a.active-Omz_X2q6')).toHaveText('新闻')
    await expect(panel.locator('.subcategories-Omz_X2q6 a .menuItemHeader-Omz_X2q6')).toHaveText([
      '概览', '企业活动', 'Reuters', 'BusinessWire', 'FX168', 'Gelonghui', 'GlobeNewswire', 'PANews',
    ])
    await page.screenshot({ path: test.info().outputPath('news-menu-desktop.png') })
    await panel.locator('a[href="/news/top-providers/reuters/"]').hover()
    await expect(panel).toBeVisible()
    await expect(replica.locator('.replica-menu')).toHaveCount(0)

    // 切到新闻流必须清除新闻选中和右栏，再次进入新闻仍能正常展开。
    await panel.locator('.categories-Omz_X2q6 a[href="/news-flow/"]').hover()
    await expect(panel.locator('a.active-Omz_X2q6')).toHaveCount(0)
    await expect(panel.locator('.subcategories-Omz_X2q6')).toHaveCount(0)
    await page.screenshot({ path: test.info().outputPath('news-menu-flow-hover.png') })
    await panel.locator('.categories-Omz_X2q6 a').first().hover()
    await expect(panel.locator('.subcategories-Omz_X2q6')).toBeVisible()

    await market.hover()
    await expect(panel).not.toBeVisible()
    await expect(marketPanel.locator('.categories-Omz_X2q6 a.menuItem-Omz_X2q6').filter({ hasText: '新闻' })).toHaveCount(0)
    await marketPanel.locator('.categories-Omz_X2q6 a.menuItem-Omz_X2q6').filter({ hasText: '全球市场' }).hover()
    await expect(marketPanel.locator('.subcategories-Omz_X2q6 a[href="/markets/indices/"]')).toHaveText(/指数/)
    await expect(marketPanel.locator('.subcategories-Omz_X2q6 a[href="/markets/world-economy/"]')).toHaveText(/世界经济/)
    for (const category of ['全球市场', '国家/地区']) {
      await marketPanel.locator('.categories-Omz_X2q6 a.menuItem-Omz_X2q6').filter({ hasText: category }).hover()
      await expect(marketPanel).toHaveAttribute('data-replica-state', `variant:${category}`)
      await expect(marketPanel.locator('.categories-Omz_X2q6 a.menuItem-Omz_X2q6').filter({ hasText: '新闻' })).toHaveCount(0)
    }

    // 键盘聚焦也应展开新闻，Escape 关闭后同步展开状态。
    await news.focus()
    await expect(news).toHaveAttribute('aria-expanded', 'true')
    await expect(panel.locator('.categories-Omz_X2q6 a.menuItem-Omz_X2q6')).toHaveText(['新闻', '新闻流'])
    await expect(panel.locator('a.active-Omz_X2q6')).toHaveCount(0)
    await expect(panel.locator('.subcategories-Omz_X2q6')).toHaveCount(0)
    await expect(replica.locator('[data-replica-menu]:visible')).toHaveCount(1)
    await panel.locator('.categories-Omz_X2q6 a').first().focus()
    await expect(panel.locator('.subcategories-Omz_X2q6')).toBeVisible()
    await panel.locator('.categories-Omz_X2q6 a[href="/news-flow/"]').focus()
    await expect(panel.locator('a.active-Omz_X2q6')).toHaveCount(0)
    await expect(panel.locator('.subcategories-Omz_X2q6')).toHaveCount(0)
    await panel.locator('.categories-Omz_X2q6 a[href="/news-flow/"]').press('Escape')
    await expect(panel).not.toBeVisible()
    await expect(news).toHaveAttribute('aria-expanded', 'false')
  })
}

test('窄屏顶部导航保留新闻入口且菜单不超出视口', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 })
  await page.goto('/')
  const replica = page
  // 等待静态页全部交互绑定后再操作移动菜单，避免首屏资源加载竞争。
  await expect(page.locator('html')).toHaveAttribute('data-replica-interactions-ready', 'true')
  await replica.locator('.js-header-main-menu-mobile-button').click()
  const menu = replica.locator('.replica-menu')
  await expect(menu.getByRole('link', { name: '新闻', exact: true })).toHaveAttribute('href', '/news/')
  expect(await menu.evaluate(element => {
    const bounds = element.getBoundingClientRect()
    return bounds.left >= 0 && bounds.right <= element.ownerDocument.defaultView!.innerWidth
  })).toBe(true)
  await page.screenshot({ path: test.info().outputPath('news-menu-mobile.png') })
})

test('首页展示鲨鱼主视觉并通过入口进入市场内容', async ({ page }) => {
  await page.goto('/')
  const replica = page.locator('[data-native-page]:not(.preparing)')

  await expect.poll(async () => replica.getAttribute('data-page-title')).toContain('交易视界')
  await expect.poll(async () => page.locator('[data-native-page]:not(.preparing)').evaluate(
    (element: HTMLElement) => element.dataset.sourcePath,
  )).toBe('/')

  // 首页只保留主视觉，历史指数行情由市场页的开源图表承载。
  await expect(replica.getByRole('heading', { name: '让每一次市场分析更有依据' })).toBeVisible()
  await expect(replica.locator('.replica-home-shark-ocean')).toBeVisible()
  await replica.getByRole('link', { name: '探索市场', exact: true }).click()
  await expect(page).toHaveURL(/#\/markets\/china\/$/)
  await expect(replica.locator('#indices-market-summary')).toBeVisible({ timeout: 15_000 })
  await expect(replica.locator('.replica-chart-data-note')).toContainText(/行情|快照|AKShare/)
  await expect(replica.locator('.market-index-plot')).toHaveAttribute('aria-label', /上证综合指数/)
})

test('中国市场页面可直达、刷新并沿用原页面内容', async ({ page }) => {
  await page.goto('/#/markets/china/')

  await expect.poll(async () => page.locator('[data-native-page]:not(.preparing)').evaluate(
    (element: HTMLElement) => element.dataset.pageTitle,
  )).toBe('今日金融市场：中国 — 交易视界')
  await expect.poll(async () => page.locator('[data-native-page]:not(.preparing)').evaluate(
    (element: HTMLElement) => element.dataset.sourcePath,
  )).toBe('/markets/china/')

  // 不能只检查标题；主要指数应有报价、主图及明确的数据说明。
  const summary = page.locator('[data-native-page]:not(.preparing)').locator('#indices-market-summary')
  await expect(summary).toBeVisible({ timeout: 15_000 })
  await expect(summary.locator('.market-index-card')).toHaveCount(10)
  await expect.poll(() => summary.locator('.js-symbol-last').evaluateAll(nodes =>
    nodes.filter(node => node.textContent?.trim() && node.textContent.trim() !== '—').length,
  )).toBeGreaterThan(0)
  await expect(summary.locator('.market-index-plot')).toBeVisible()
  await expect(summary.locator('.replica-chart-data-note')).not.toContainText('示意曲线')

  await page.reload()
  await expect.poll(async () => page.locator('[data-native-page]:not(.preparing)').evaluate(
    (element: HTMLElement) => element.dataset.sourcePath,
  )).toBe('/markets/china/')
  await expect(summary.locator('.market-index-plot')).toBeVisible()
})

// 完整代码、旧裸代码及连字符形式都必须保持同一个中国股票快照。
for (const stock of [
  { query: 'SZSE:002594', symbol: 'SZSE:002594', name: '比亚迪' },
  { query: 'SSE:600036', symbol: 'SSE:600036', name: '招商银行' },
  { query: '002594', symbol: 'SZSE:002594', name: '比亚迪' },
  { query: 'SZSE-300750', symbol: 'SZSE:300750', name: '宁德时代' },
]) {
  test(`股票图表刷新保持品种：${stock.query}`, async ({ page }) => {
    await page.goto(`/#/chart/?symbol=${encodeURIComponent(stock.query)}`)
    const replica = page.locator('[data-native-page]:not(.preparing)')
    await expect(replica.locator('#detail-name')).toHaveText(stock.name)
    // 子页面也必须保存完整代码，防止在父级尚未同步时刷新导致假通过。
    await expect.poll(() => page.locator('[data-native-page]:not(.preparing)').evaluate(
      () => new URLSearchParams(location.hash.split('?')[1]).get('symbol'),
    )).toBe(stock.symbol)
    await expect.poll(() => page.evaluate(() => location.hash)).toBe(`#/chart/?symbol=${encodeURIComponent(stock.symbol)}`)

    await page.reload()
    await expect(replica.locator('#detail-name')).toHaveText(stock.name)
    await expect(replica.locator('.demo')).toHaveText('历史行情快照')
    await expect(replica.locator('#notice-dialog')).not.toBeVisible()
  })
}

test('图表内切换品种同步父级地址，刷新保持选择', async ({ page }) => {
  await page.goto('/#/chart/?symbol=SZSE%3A002594')
  const replica = page.locator('[data-native-page]:not(.preparing)')
  await expect(replica.locator('#detail-name')).toHaveText('比亚迪')
  await replica.locator('.watch-row[data-symbol="MSFT"]').click()
  await expect.poll(() => page.evaluate(() => location.hash)).toBe('#/chart/?symbol=NASDAQ%3AMSFT')
  await page.reload()
  await expect(replica.locator('#detail-name')).toHaveText('微软公司')
})

// 每种清单故障都应显示可重试状态，恢复后仍打开原来的目标页。
for (const failure of ['network', 'http', 'json', 'schema']) {
  test(`路由清单失败后可重试：${failure}`, async ({ page }) => {
    await page.route('**/replica-routes.json', async (route) => {
      if (failure === 'network') return route.abort('failed')
      await route.fulfill({
        status: failure === 'http' ? 503 : 200,
        contentType: 'application/json',
        body: failure === 'json' ? '{broken' : '{}',
      })
    })
    await page.goto('/#/markets/china/')
    await expect(page.getByRole('alert')).toContainText('页面目录加载失败')
    await expect(page.locator('[data-native-page]:not(.preparing)')).toHaveCount(0)

    await page.unroute('**/replica-routes.json')
    await page.getByRole('button', { name: '重新加载' }).click()
    await expect(page.locator('[data-native-page]:not(.preparing)').locator('.market-index-plot')).toBeVisible({ timeout: 15_000 })
    await expect(page).toHaveURL(/#\/markets\/china\/$/)
  })
}

test('站内跳转同步浏览器历史，未知路由显示本地 404', async ({ page }) => {
  await page.goto('/#/')
  const frame = page.locator('[data-native-page]:not(.preparing)')
  const replica = page.locator('[data-native-page]:not(.preparing)')

  // 从顶栏进入国家/地区中的中国页，返回时回到落地页。
  const market = page.locator('a[data-main-menu-root-track-id="markets"]')
  await expect(market).toHaveAttribute('href', '/markets/china/')
  await market.click()

  await expect(page).toHaveURL(/#\/markets\/china\/$/, { timeout: 15_000 })
  await expect.poll(async () => frame.evaluate(
    (element: HTMLElement) => element.dataset.sourcePath,
  )).toBe('/markets/china/')

  await page.goBack()
  await expect(page).toHaveURL(/#\/$/)
  await expect.poll(async () => frame.evaluate(
    (element: HTMLElement) => element.dataset.sourcePath,
  )).toBe('/')

  await page.goto('/#/page-that-does-not-exist/')
  await expect.poll(async () => frame.evaluate(
    (element: HTMLElement) => element.dataset.sourcePath,
  )).toBe('/page-that-does-not-exist/')
  await expect(page.locator('[data-native-page]:not(.preparing)').locator('h1')).toHaveText('页面内容暂不可用')
})

test('中国市场移动端图表和数据说明保持可读', async ({ page }) => {
  // 检查新加入的图表和说明不会超出窄屏，截图保存在测试输出目录。
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/#/markets/china/')
  const summary = page.locator('[data-native-page]:not(.preparing)').locator('#indices-market-summary')
  const plot = summary.locator('.market-index-plot')
  await expect(plot).toBeVisible({ timeout: 15_000 })
  await expect(summary.locator('.replica-chart-data-note')).toBeVisible()
  const fitsViewport = await summary.evaluate((element) => {
    const view = element.ownerDocument.defaultView!
    const viewport = view.innerWidth
    const contentFits = ['.market-index-plot', '.replica-chart-data-note', '.wrapper-lvPkGYkk .js-symbol-last'].every((selector) => {
      const rect = element.querySelector(selector)!.getBoundingClientRect()
      return rect.width > 0 && rect.left >= 0 && rect.right <= viewport + 1
    })
    // 图表使用 Canvas 绘制，检查画布没有越出可视绘图区。
    const plot = element.querySelector('.market-index-plot')!
    const canvas = plot.querySelector('canvas')
    if (!canvas) return false
    const plotBounds = plot.getBoundingClientRect()
    const canvasBounds = canvas.getBoundingClientRect()
    return contentFits && canvasBounds.left >= plotBounds.left && canvasBounds.right <= plotBounds.right + 1
  })
  expect(fitsViewport).toBe(true)
  await summary.scrollIntoViewIfNeeded()
  await page.screenshot({ path: test.info().outputPath('china-mobile.png') })
})
