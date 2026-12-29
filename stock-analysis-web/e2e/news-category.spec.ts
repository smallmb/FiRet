import { expect, test } from './fixtures'

// 分区标题和继续阅读应进入选中分类的独立列表，只有更多新闻进入新闻流。
for (const item of [
  { key: 'market', region: '市场', title: '市场新闻', choice: '股票', route: '/news/markets/stocks/', filter: 'market=stock', value: 'stocks' },
  { key: 'activity', region: '企业活动', title: '企业活动', choice: '财务报表', route: '/news/corporate-activity/financial-statements/', filter: 'activity=financial_statement', value: 'financial_statement' },
  { key: 'source', region: '顶级供应商', title: '顶级供应商', choice: 'Gelonghui', route: '/news/top-providers/gelonghui/', filter: 'source=Gelonghui', value: 'gelonghui' },
]) {
  test(`概览标题和继续阅读进入原站分类路径：${item.key}`, async ({ page }) => {
    await page.goto('/#/news/')
    const frame = page
    await expect(frame.locator('.no-card').first()).toBeVisible({ timeout: 15_000 })
    const section = frame.getByRole('region', { name: item.region, exact: true })
    await section.getByRole('tab', { name: item.choice, exact: true }).click()
    const title = section.locator('.containerLink-QjjAoTcT')
    await expect(title).toHaveAttribute('href', '/#' + item.route)
    await expect(section.getByRole('link', { name: '继续阅读', exact: true })).toHaveAttribute('href', '/#' + item.route)
    await title.click()
    await expect(page).toHaveURL(new RegExp('#' + item.route + '$'))
    await expect(frame.getByRole('heading', { name: item.title, exact: true })).toBeVisible()
    const navigation = frame.getByRole('navigation', { name: item.title + '分类', exact: true })
    await expect(navigation.getByRole('link', { name: item.choice, exact: true })).toHaveAttribute('aria-current', 'page')
    if (item.key === 'activity') await expect(frame.locator('.no-empty')).toContainText('暂无该分类新闻')
    else await expect(frame.locator('.no-list-card').first()).toBeVisible({ timeout: 15_000 })
    await page.reload()
    await expect(navigation.getByRole('link', { name: item.choice, exact: true })).toHaveAttribute('aria-current', 'page')
    await frame.locator('[data-qa-id="more-in-news-flow-button"]').click()
    await expect(page).toHaveURL(new RegExp('#/news-flow/\\?' + item.filter))
    await page.goBack()
    await expect(frame.getByRole('heading', { name: item.title, exact: true })).toBeVisible()
    await frame.getByRole('navigation', { name: '面包屑导航', exact: true }).getByRole('link', { name: '新闻', exact: true }).click()
    await expect(page).toHaveURL(/#\/news\/$/)
  })
}

for (const width of [1440, 375]) {
  test(`市场分类链接切换和列表布局：${width}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/#/news/markets/all/')
    const frame = page
    await expect(frame.locator('.no-list-card').first()).toBeVisible({ timeout: 15_000 })
    const navigation = frame.getByRole('navigation', { name: '市场新闻分类', exact: true })
    await expect(navigation.getByRole('link')).toHaveCount(4)
    if (width >= 1024) {
      // 依据原站命名网格验证日期在商品左侧，防止标题与数据列错位。
      const first = frame.locator('.no-list-card').first()
      const date = (await first.locator('time').boundingBox())!
      const symbol = (await first.locator('.logo-iseopIp3').boundingBox())!
      expect(date.x).toBeLessThan(symbol.x)
    }
    await page.screenshot({ path: test.info().outputPath('market-category.png') })
    expect(await frame.locator('body').evaluate(node => node.scrollWidth <= node.ownerDocument.defaultView!.innerWidth + 1)).toBe(true)
    await navigation.getByRole('link', { name: '经济', exact: true }).click()
    // 分类链接由 Vue 路由切换，保持原有的就绪超时。
    await expect(page).toHaveURL(/#\/news\/markets\/economy\/$/, { timeout: 15_000 })
    await expect(frame.locator('.no-empty')).toContainText('暂无该分类新闻')
    await page.goBack()
    await expect(frame.locator('.no-list-card').first()).toBeVisible({ timeout: 15_000 })
  })
}
