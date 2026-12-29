import { expect, test } from './fixtures'

const exampleId = 'snapshot-cc61b9f40407720f'

test('图一静态文章展示完整正文与来源结构，切换后不串文', async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1200 })
  const remote: string[] = []
  page.on('request', request => { if (/news-mediator|news-headlines|\/news\/gelonghui:/.test(request.url())) remote.push(request.url()) })
  await page.goto(`/#/news-flow/?article=${exampleId}`)
  const frame = page.locator('[data-native-page]:not(.preparing)')
  await expect(frame.locator('.nf-reader h2')).toContainText('中联重科', { timeout: 15_000 })
  await expect(frame.getByRole('navigation', { name: '文章面包屑' })).toContainText('Gelonghui')
  await expect(frame.locator('.nf-article-body p')).toHaveCount(2)
  await expect(frame.locator('.nf-article-body')).toContainText('主要原因：第一是公司根据汇率波动')
  await expect(frame.locator('.nf-inline-symbol')).toHaveAttribute('data-symbol-filter', 'SZSE:000157')
  await expect(frame.locator('[data-qa-id="news-tags-list"]')).toHaveText('Gelonghui中国股票')
  await expect(frame.locator('[data-qa-id="read-more-button"]')).toHaveAttribute('href', 'https://www.gelonghui.com/news/5342664')
  await expect(frame.locator('.nf-article-footnote')).toContainText('静态正文示例')
  await frame.locator('.nf-article-source .logoLight-K4oyviF5').evaluate((image: HTMLImageElement) => image.decode())
  expect(await frame.locator('.nf-reader img').evaluateAll(images => images.every(image => new URL((image as HTMLImageElement).src).origin === location.origin))).toBe(true)
  await page.screenshot({ path: test.info().outputPath('full-article.png') })
  const other = frame.locator('.nf-news-row').filter({ hasText: 'Melexis执行长' })
  await other.click()
  await expect(frame.locator('.nf-body-unavailable')).toContainText('此新闻仅提供标题')
  await expect(frame.locator('.nf-article-body')).toHaveCount(0)
  await expect(frame.locator('[data-qa-id="read-more-button"]')).toContainText('Reuters')
  expect(remote).toEqual([])
})

test('正文文本转义，未知股票片段和标题权限不能变成正文', async ({ page }) => {
  await page.route('**/news-preview.json', async route => {
    const response = await route.fetch()
    const data = await response.json()
    const example = data.items.find((item: { id: string }) => item.id === exampleId)
    example.article.paragraphs[0].segments = [{ text: '<img src=x onerror=alert(1)>正文按文本显示' }]
    await route.fulfill({ json: data })
  })
  await page.goto(`/#/news-flow/?article=${exampleId}`)
  const frame = page.locator('[data-native-page]:not(.preparing)')
  await expect(frame.locator('.nf-article-body')).toContainText('<img src=x onerror=alert(1)>正文按文本显示')
  await expect(frame.locator('.nf-article-body img')).toHaveCount(0)
  await page.unroute('**/news-preview.json')
  await page.route('**/news-preview.json', async route => {
    const response = await route.fetch()
    const data = await response.json()
    const example = data.items.find((item: { id: string }) => item.id === exampleId)
    example.article.paragraphs[0].segments = [{ symbol: 'javascript:alert(1)' }]
    await route.fulfill({ json: data })
  })
  await page.reload()
  await expect(frame.locator('.nf-body-unavailable')).toContainText('正文尚未收录')
  await expect(frame.locator('.nf-article-body')).toHaveCount(0)
  await page.unroute('**/news-preview.json')
  await page.route('**/news-preview.json', async route => {
    const response = await route.fetch()
    const data = await response.json()
    data.items.find((item: { id: string }) => item.id === exampleId).headline_only = true
    await route.fulfill({ json: data })
  })
  await page.reload()
  await expect(frame.locator('.nf-body-unavailable')).toContainText('此新闻仅提供标题')
  await expect(frame.locator('.nf-article-body')).toHaveCount(0)
})

test('文章标签进入本地分类列表', async ({ page }) => {
  await page.goto(`/#/news-flow/?article=${exampleId}`)
  const frame = page.locator('[data-native-page]:not(.preparing)')
  await expect(frame.locator('.nf-reader h2')).toBeVisible({ timeout: 15_000 })
  await frame.locator('[data-qa-id="news-tags-list"]').getByRole('link', { name: 'Gelonghui', exact: true }).click()
  await expect(frame.getByRole('heading', { name: '顶级供应商', exact: true })).toBeVisible({ timeout: 15_000 })
  await expect(frame.getByRole('navigation', { name: '顶级供应商分类' }).getByRole('link', { name: 'Gelonghui', exact: true })).toHaveAttribute('aria-current', 'page')
})
