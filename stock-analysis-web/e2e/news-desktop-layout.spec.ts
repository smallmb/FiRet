import { expect, test } from './fixtures'

test.beforeEach(async ({ page }) => {
  // 仅记录页面脚本异常，辅助区分静态资源加载和界面回归。
  page.on('pageerror', error => console.error(error.message))
})

for (const width of [1440, 2560]) {
  test(`新闻默认窄列表与居中阅读布局：${width}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 1080 })
    await page.goto('/#/news/')
    const frame = page.locator('[data-native-page]:not(.preparing)')
    const market = page.getByRole('region', { name: '市场', exact: true })
    await expect(page.locator('.no-card').first()).toBeVisible({ timeout: 15_000 })
    await expect(market.locator('[role="tab"] .tabContent-RKKTRhZ6')).toHaveText(['全部', '股票', '经济'])
    // 布局回归固定选择公开正文，权限页没有正文列，单独由文章权限测试覆盖。
    await market.locator('.no-card').filter({ hasText: '明阳电气' }).first().click()
    await expect(page).toHaveURL(/#\/news-flow\/\?article=snapshot-/, { timeout: 15_000 })
    await expect(frame.locator('.nf-reader h2')).toBeVisible({ timeout: 15_000 })
    const sidebar = frame.locator('.nf-feed')
    const reader = frame.locator('.nf-reader')
    const article = frame.locator('.nf-article')
    await expect.poll(async () => Math.abs((await sidebar.boundingBox())!.width - 400)).toBeLessThan(2)
    const pane = (await reader.boundingBox())!
    const body = (await article.boundingBox())!
    expect(body.width).toBeLessThanOrEqual(width >= 1920 ? 1125 : 681)
    expect((await frame.locator('.nf-article-main').boundingBox())!.width).toBeLessThanOrEqual(681)
    expect(Math.abs(body.x + body.width / 2 - pane.x - pane.width / 2)).toBeLessThan(2)
    await page.screenshot({ path: test.info().outputPath('default-reader.png') })
    const separator = frame.getByRole('separator', { name: '调整阅读区宽度' })
    // 从实际尺寸调整后，Home 恢复指定默认宽度，刷新也重新采用该默认值。
    await separator.press('ArrowRight')
    expect((await sidebar.boundingBox())!.width).toBeGreaterThan(440)
    await separator.press('Home')
    await expect.poll(async () => Math.abs((await sidebar.boundingBox())!.width - 400)).toBeLessThan(2)
    await expect(page).toHaveURL(/article=snapshot-/)
    await page.reload()
    await expect(reader.locator('h2')).toBeVisible({ timeout: 15_000 })
    await expect.poll(async () => Math.abs((await sidebar.boundingBox())!.width - 400)).toBeLessThan(2)
    await frame.getByRole('button', { name: '关闭阅读区', exact: true }).click()
    await expect(reader).not.toBeVisible()
    const fullWidth = (await frame.locator('.nf-app').boundingBox())!.width
    await expect.poll(async () => (await sidebar.boundingBox())!.width).toBe(fullWidth)
  })
}

test('市场分类页移除指定入口并保留经济分类', async ({ page }) => {
  await page.goto('/#/news/markets/all/')
  const frame = page
  const navigation = frame.getByRole('navigation', { name: '市场新闻分类', exact: true })
  await expect(frame.locator('.no-list-card').first()).toBeVisible({ timeout: 15_000 })
  await expect(navigation.getByRole('link')).toHaveText(['全部', '股票', '经济', '更多新闻'])
  await navigation.getByRole('link', { name: '经济', exact: true }).click()
  await expect(frame.locator('.no-empty')).toContainText('暂无该分类新闻')
})
