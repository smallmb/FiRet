import { expect, test } from './fixtures'

const zoomlion = 'snapshot-cc61b9f40407720f'
const mingyang = 'snapshot-7bbacfd8e5e07fa8'
const businesswire = 'snapshot-f5deaf25cfe76ef8'
const donaldson = 'snapshot-e53cdc46a073010d'
const reuters = 'snapshot-e3cb84cf52707742'

test('完整文章宽版与窄桌面堆叠、推荐切换和刷新', async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1200 })
  const online: string[] = []
  page.on('request', request => {
    // 文章和图表展示仅使用本地数据，不向原站新闻或行情服务发起请求。
    if (/news-mediator|news-headlines|symbol-search|scanner\.tradingview|data\.tradingview/.test(request.url())) online.push(request.url())
  })
  await page.goto(`/#/news-flow/?article=${zoomlion}`)
  const frame = page.locator('[data-native-page]:not(.preparing)')
  const main = frame.locator('.nf-article-main')
  const sidebar = frame.locator('.nf-article-sidebar')
  await expect(frame.locator('.nf-article-body')).toContainText('主要原因：第一')
  const bodyBounds = (await main.boundingBox())!
  const sideBounds = (await sidebar.boundingBox())!
  expect(Math.abs(bodyBounds.width - 680)).toBeLessThan(2)
  expect(Math.abs(sideBounds.width - 380)).toBeLessThan(2)
  expect(Math.abs(sideBounds.x - bodyBounds.x - bodyBounds.width - 64)).toBeLessThan(2)
  expect(Math.abs(sideBounds.y - bodyBounds.y)).toBeLessThan(2)
  await expect(frame.locator('.nf-chart-section h3')).toHaveText('000157图表')
  await expect(frame.getByRole('button', { name: '在超级图表上分析' })).toBeDisabled()
  await expect(frame.locator('.nf-chart-placeholder')).toContainText('尚未接入')
  await expect(frame.locator('.nf-latest-list .nf-related-card')).toHaveCount(15)
  const related = frame.locator('.nf-provider-list')
  await expect(related.locator(`[data-news-id="${zoomlion}"]`)).toHaveCount(0)
  await expect(related.locator('.nf-related-provider')).toHaveText(Array(5).fill('Gelonghui'))
  await page.screenshot({ path: test.info().outputPath('article-wide.png') })
  await related.locator(`[data-news-id="${mingyang}"]`).click()
  await expect(frame.locator('[data-qa-id="news-description-title"]')).toContainText('明阳电气')
  await expect(frame.locator('.nf-chart-section h3')).toHaveText('301291图表')
  await expect(frame.locator('.nf-article-body')).not.toContainText('毛利')
  await expect(page).toHaveURL(new RegExp(`article=${mingyang}`))
  await page.reload()
  await expect(frame.locator('.nf-chart-section h3')).toHaveText('301291图表')
  await page.setViewportSize({ width: 1440, height: 1080 })
  await expect.poll(async () => (await sidebar.boundingBox())!.y - (await main.boundingBox())!.y - (await main.boundingBox())!.height).toBeGreaterThanOrEqual(30)
  expect((await frame.locator('.nf-article-footer').boundingBox())!.y).toBeGreaterThan((await sidebar.boundingBox())!.y)
  expect(await frame.locator('.nf-reader').evaluate(node => node.scrollWidth <= node.clientWidth + 1)).toBe(true)
  await page.screenshot({ path: test.info().outputPath('article-stacked.png') })
  expect(online).toEqual([])
})

test('商业通讯长文摘要按原站保留列表、强调和版权，推荐随来源变化', async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1200 })
  await page.goto(`/#/news-flow/?article=${businesswire}`)
  const frame = page.locator('[data-native-page]:not(.preparing)')
  await expect(frame.locator('.nf-article-body ul li')).toHaveCount(4)
  await expect(frame.locator('.nf-article-body strong')).toHaveCount(2)
  await expect(frame.locator('.nf-article-body em')).toHaveCount(1)
  await expect(frame.locator('.nf-article-footnote')).toContainText('并非来源全文')
  await expect(frame.locator('.nf-article-copyright')).toContainText('Business Wire')
  await expect(frame.locator('[data-qa-id="news-tags-list"]')).toHaveText('BusinessWire')
  await expect(frame.locator('[data-qa-id="read-more-button"]')).toHaveCount(0)
  await expect(frame.locator('.nf-chart-section h3')).toHaveText('NIQ图表')
  await expect(frame.locator('.nf-provider-list .nf-related-provider')).toHaveText(['BusinessWire'])
  await expect(frame.locator('.nf-article-source .logoLight-K4oyviF5')).toHaveAttribute('src', '/assets/news-businesswire-light.svg')
  await expect(frame.locator('.nf-article-body a')).toHaveAttribute('rel', 'noopener noreferrer')
  await page.screenshot({ path: test.info().outputPath('article-businesswire.png') })
  await frame.locator(`.nf-provider-list [data-news-id="${donaldson}"]`).click()
  await expect(frame.locator('.nf-chart-section h3')).toHaveText('DCI图表')
  await expect(frame.locator('.nf-article-body')).toContainText('Alpha-Pore')
  await expect(frame.locator('.nf-article-body')).not.toContainText('NIQ发布')
  await expect(frame.locator('.nf-provider-list .nf-related-title')).toContainText('NIQ发布')
  expect(await frame.locator('.nf-reader img').evaluateAll(images => images.every(image => new URL((image as HTMLImageElement).src).origin === location.origin))).toBe(true)
  // 新增的来源图标及侧栏沿用现有主题变量，验证深色模式下没有亮底模块。
  await frame.locator('.page-document').evaluate(node => { node.classList.remove('theme-light'); node.classList.add('theme-dark'); node.dataset.theme = 'dark' })
  await expect(frame.locator('.nf-article-source .logoDark-K4oyviF5')).toBeVisible()
  await expect(frame.locator('.nf-article-source .logoLight-K4oyviF5')).not.toBeVisible()
  await expect(frame.locator('.nf-reader')).toHaveCSS('background-color', 'rgb(19, 23, 34)')
  await page.screenshot({ path: test.info().outputPath('article-businesswire-dark.png') })
})

test('受限文章使用独立权限布局，不显示正文、图表和来源推荐', async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1200 })
  await page.goto(`/#/news-flow/?article=${reuters}`)
  const frame = page.locator('[data-native-page]:not(.preparing)')
  await expect(frame.getByRole('note', { name: '文章访问权限' })).toContainText('阅读全文')
  await expect(frame.locator('.nf-access-gate a')).toHaveAttribute('rel', 'noopener noreferrer')
  await expect(frame.locator('.nf-article-body, .nf-article-sidebar, .nf-article-footer')).toHaveCount(0)
  await page.screenshot({ path: test.info().outputPath('article-restricted.png') })
  await frame.locator(`.nf-news-row[data-news-id="${mingyang}"]`).click()
  await expect(frame.locator('.nf-access-gate')).toHaveCount(0)
  await expect(frame.locator('.nf-article-body')).toContainText('明阳电气')
})

test('国家筛选和来源目录正确接受境外样例，不标成中国股票', async ({ page }) => {
  await page.goto('/#/news-flow/?country=cn')
  const frame = page.locator('[data-native-page]:not(.preparing)')
  await expect(frame.locator('.nf-news-row').first()).toBeVisible({ timeout: 15_000 })
  await expect(frame.locator(`.nf-news-row[data-news-id="${businesswire}"]`)).toHaveCount(0)
  await expect(frame.locator(`.nf-news-row[data-news-id="${mingyang}"]`)).toHaveCount(1)
  await page.goto('/#/news/top-providers/business_wire/')
  await expect(frame.locator('.no-card')).toHaveCount(2)
  await frame.locator('.no-card').filter({ hasText: 'NIQ发布' }).click()
  await expect(frame.locator('.nf-chart-section h3')).toHaveText('NIQ图表')
  await expect(frame.locator('[data-qa-id="news-tags-list"]')).not.toContainText('中国股票')
})

test('富文本链接和列表仍经过校验，不允许恶意正文进入 DOM', async ({ page }) => {
  await page.route('**/news-preview.json', async route => {
    const response = await route.fetch()
    const data = await response.json()
    const item = data.items.find((row: { id: string }) => row.id === businesswire)
    item.article.paragraphs[0].segments = [{ text: '<svg onload=alert(1)>按文本展示', bold: true }]
    await route.fulfill({ json: data })
  })
  await page.goto(`/#/news-flow/?article=${businesswire}`)
  const frame = page.locator('[data-native-page]:not(.preparing)')
  await expect(frame.locator('.nf-article-body strong').first()).toContainText('<svg onload=alert(1)>按文本展示')
  await expect(frame.locator('.nf-article-body svg')).toHaveCount(0)
  await page.unroute('**/news-preview.json')
  await page.route('**/news-preview.json', async route => {
    const response = await route.fetch()
    const data = await response.json()
    data.items.find((row: { id: string }) => row.id === businesswire).article.paragraphs[2].items[0].segments = [{ text: '恶意链接', href: 'javascript:alert(1)' }]
    await route.fulfill({ json: data })
  })
  await page.reload()
  await expect(frame.locator('.nf-body-unavailable')).toContainText('正文尚未收录')
  await expect(frame.locator('.nf-article-body')).toHaveCount(0)
})
