import { expect, test } from './fixtures'

test('新闻概览从悬停菜单进入，分类、刷新和新闻流互通', async ({ page }) => {
  await page.goto('/')
  const frame = page
  await frame.locator('[data-main-menu-root-track-id="news"]').hover()
  const menu = frame.locator('[data-replica-menu="新闻"]')
  await menu.locator('.categories-Omz_X2q6 a').first().hover()
  await menu.getByRole('link', { name: '概览', exact: true }).click()
  await expect(page).toHaveURL(/#\/news\/$/)
  await expect(frame.locator('.no-card').first()).toBeVisible({ timeout: 15_000 })
  await expect(frame.locator('.no-preview-note')).toContainText('非实时')
  const market = frame.getByRole('region', { name: '市场', exact: true })
  await market.getByRole('tab', { name: '经济', exact: true }).click()
  await expect(market).toContainText('暂无该分类新闻')
  const provider = frame.getByRole('region', { name: '顶级供应商', exact: true })
  await provider.getByRole('tab', { name: 'Gelonghui', exact: true }).click()
  await expect(provider.locator('.no-provider').first()).toHaveText('Gelonghui')
  await page.reload()
  await expect(market.getByRole('tab', { name: '经济', exact: true })).toHaveAttribute('aria-selected', 'true')
  await expect(provider.getByRole('tab', { name: 'Gelonghui', exact: true })).toHaveAttribute('aria-selected', 'true')
  await provider.getByRole('link', { name: '继续阅读', exact: true }).click()
  await expect(page).toHaveURL(/#\/news\/top-providers\/gelonghui\/$/)
  await expect(frame.getByRole('heading', { name: '顶级供应商', exact: true })).toBeVisible()
  await frame.locator('[data-qa-id="more-in-news-flow-button"]').click()
  await expect(page).toHaveURL(/#\/news-flow\/\?source=Gelonghui/)
  await expect(page.locator('[data-native-page]:not(.preparing)').locator('.nf-news-row').first()).toBeVisible({ timeout: 15_000 })
  await page.goBack()
  await expect(frame.locator('.no-card').first()).toBeVisible({ timeout: 15_000 })
})

test('概览卡片可阅读本地文章，热门故事保留列表', async ({ page }) => {
  await page.goto('/#/news/')
  const frame = page
  await expect(frame.locator('.no-card').first()).toBeVisible({ timeout: 15_000 })
  const title = await frame.locator('.no-card').first().locator('[data-qa-id="news-headline-title"]').textContent()
  await frame.locator('.no-card').first().click()
  await expect(page.locator('[data-native-page]:not(.preparing)').locator('.nf-reader h2')).toHaveText(title ?? '', { timeout: 15_000 })
  await page.goto('/#/news/top-stories/all/')
  await expect(frame.locator('.no-list-card').first()).toBeVisible({ timeout: 15_000 })
  await expect(frame.getByRole('heading', { name: '热门故事', exact: true })).toBeVisible()
  await expect(frame.locator('[data-qa-id="news-card-skeleton-list-view"]')).toHaveCount(0)
})

for (const failure of ['network', 'schema', 'empty']) {
  test(`概览本地样本状态与重试：${failure}`, async ({ page }) => {
    await page.route('**/news-preview.json', route => failure === 'network' ? route.abort() : route.fulfill({ json: failure === 'schema' ? {} : { source: 'local_snapshot', as_of: '2026-10-29T02:15:38Z', items: [] } }))
    await page.goto('/#/news/')
    const frame = page
    const market = frame.getByRole('region', { name: '市场', exact: true })
    await expect(market).toContainText(failure === 'empty' ? '暂无该分类新闻' : '新闻加载失败')
    if (failure !== 'empty') {
      await page.unroute('**/news-preview.json')
      await market.getByRole('button', { name: '重新加载', exact: true }).click()
      await expect(market.locator('.no-card').first()).toBeVisible({ timeout: 15_000 })
    }
  })
}

for (const width of [1440, 768, 375]) {
  test(`概览响应式、分区导航与键盘：${width}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/#/news/')
    const frame = page
    await expect(frame.locator('.no-card').first()).toBeVisible({ timeout: 15_000 })
    await page.screenshot({ path: test.info().outputPath('overview.png'), fullPage: true })
    const overflow = await frame.locator('body').evaluate(node => ({ width: node.ownerDocument.defaultView!.innerWidth, scroll: node.scrollWidth, nodes: [...node.querySelectorAll('*')].filter(child => child.getBoundingClientRect().right > node.ownerDocument.defaultView!.innerWidth + 2).slice(-14).map(child => ({ cls: child.className, right: child.getBoundingClientRect().right })) }))
    expect(overflow.scroll, JSON.stringify(overflow)).toBeLessThanOrEqual(overflow.width + 1)
    const market = frame.getByRole('region', { name: '市场', exact: true })
    await market.getByRole('tab', { name: '全部', exact: true }).press('ArrowRight')
    await expect(market.getByRole('tab', { name: '股票', exact: true })).toHaveAttribute('aria-selected', 'true')
    await frame.getByRole('tablist', { name: '新闻分区', exact: true }).getByRole('tab', { name: '企业活动', exact: true }).click()
    await expect(frame.getByRole('region', { name: '企业活动', exact: true })).toContainText('暂无该分类新闻')
    // 使用实际主题开关同一组属性验证原站变量的深色样式。
    await frame.locator('html').evaluate(node => { node.dataset.theme = 'dark'; node.classList.remove('theme-light'); node.classList.add('theme-dark') })
    // 等待原站有限时长的颜色过渡完成，再截取主题最终状态。
    await frame.locator('html').evaluate(node => Promise.all(node.getAnimations({ subtree: true }).filter(animation => animation.effect?.getTiming().iterations !== Infinity).map(animation => animation.finished.catch(() => {}))))
    await page.screenshot({ path: test.info().outputPath('overview-dark.png') })
  })
}

test('概览标题转义且不引入新闻远程接口', async ({ page }) => {
  const remote: string[] = []
  page.on('request', request => { if (/news-mediator|symbol-search|news-headlines/.test(request.url())) remote.push(request.url()) })
  await page.route('**/news-preview.json', async route => {
    const response = await route.fetch()
    const json = await response.json()
    json.items[0].title = '<img src=x onerror=alert(1)>标题'
    await route.fulfill({ json })
  })
  await page.goto('/#/news/')
  const frame = page
  await expect(frame.locator('.no-card').first()).toContainText('<img src=x onerror=alert(1)>标题')
  await expect(frame.locator('[data-qa-id="news-headline-title"] img')).toHaveCount(0)
  expect(remote).toEqual([])
})
