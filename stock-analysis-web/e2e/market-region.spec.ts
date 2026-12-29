import { expect, test } from './fixtures'

test('地区组件复用原站桌面尺寸、搜索及深浅主题悬停', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/#/markets/')
  await expect(page).toHaveURL(/#\/markets\/china\/$/)
  const frame = page.locator('[data-native-page]:not(.preparing)')
  const heading = frame.getByRole('heading', { name: '中国大陆', exact: true })
  const trigger = frame.locator('.headerBtn-q4dkGMX6')
  await expect(heading).toHaveCSS('font-size', '56px')
  await expect(heading).toHaveCSS('line-height', '64px')
  await trigger.hover()
  await expect(trigger).toHaveCSS('background-color', 'rgb(242, 242, 242)')
  await expect(trigger).toHaveCSS('border-radius', '16px')
  await expect(trigger.locator('.flagXLarge-q4dkGMX6')).toHaveCSS('width', '56px')

  await trigger.click()
  const dialog = frame.getByRole('dialog', { name: '选择国家/地区' })
  await expect(dialog).toBeVisible()
  const bounds = (await dialog.boundingBox())!
  expect(bounds.width).toBeCloseTo(840, 0)
  expect(bounds.height).toBeCloseTo(680, 0)
  await expect(dialog.getByRole('link')).toHaveCount(2)
  await expect(dialog.locator('.container-_kQeDFSj').first()).toHaveCSS('height', '46px')
  await expect(dialog.locator('img.icon-_kQeDFSj').first()).toHaveCSS('width', '24px')
  await expect(dialog.locator('img.icon-_kQeDFSj').first()).toHaveCSS('border-radius', '50%')
  const hongKong = dialog.getByRole('link', { name: '中国香港', exact: true })
  await hongKong.hover()
  await expect(hongKong.locator('.container-_kQeDFSj')).toHaveCSS('background-color', 'rgb(242, 242, 242)')

  // 在隔离的测试页面切换主题，验证原站暗色悬停，不改变用户主题偏好。
  await frame.locator('.page-document').evaluate(element => {
    element.dataset.theme = 'dark'
    element.classList.remove('theme-light')
    element.classList.add('theme-dark')
  })
  await expect(hongKong.locator('.container-_kQeDFSj')).toHaveCSS('background-color', 'rgb(34, 34, 34)')
  await page.screenshot({ path: test.info().outputPath('market-region-dark-hover.png') })
  const search = dialog.getByRole('searchbox')
  await search.fill('香港')
  await expect(dialog.getByRole('link')).toHaveCount(1)
  await expect(hongKong).toBeVisible()
  await search.fill('不存在的地区')
  await expect(dialog.getByText('没有符合此搜索的市场')).toBeVisible()
  await expect(dialog.getByRole('link')).toHaveCount(0)
  await search.press('Escape')
  await expect(dialog).not.toBeVisible()
  await expect(trigger).toBeFocused()
  await trigger.hover()
  await expect(trigger).toHaveCSS('background-color', 'rgb(34, 34, 34)')
})

test('大陆与香港切换同步标题和行情市场，支持刷新与浏览历史', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const markets: string[] = []
  // 仅固定两地报价，让地区导航回归不依赖本机行情服务是否启动。
  await page.route('**/api/v1/market/indices?market=*', async route => {
    const market = new URL(route.request().url()).searchParams.get('market') || 'CN'
    markets.push(market)
    await route.fulfill({ json: {
      data_mode: 'live', provider: '测试行情', fetched_at: '2026-11-05T08:30:00Z',
      data: { indices: [{ symbol: market === 'HKEX' ? 'HKEX:HSI' : 'SSE:000001', code: market === 'HKEX' ? 'HSI' : '000001', name: market === 'HKEX' ? '恒生指数' : '上证综合指数', price: 1000, change_percent: 1 }] },
    } })
  })
  await page.goto('/#/markets/')
  const frame = page.locator('[data-native-page]:not(.preparing)')
  await expect(frame.getByRole('heading', { name: '中国大陆', exact: true })).toBeVisible()
  await frame.locator('.headerBtn-q4dkGMX6').click()
  const dialog = frame.getByRole('dialog', { name: '选择国家/地区' })
  const search = dialog.getByRole('searchbox')
  await search.fill('香港')
  await search.press('ArrowDown')
  await expect(dialog.locator('.selected-_kQeDFSj')).toContainText('中国香港')
  await search.press('Enter')
  await expect(page).toHaveURL(/#\/markets\/china\/\?market=HKEX$/, { timeout: 15_000 })
  await expect(frame.getByRole('heading', { name: '中国香港', exact: true })).toBeVisible()
  await expect(frame.locator('.market-index-panel')).toHaveAttribute('data-market', 'HKEX')
  await expect(frame.locator('#indices-market-summary')).toHaveAttribute('data-symbol', 'HKEX:HSI')
  await expect(frame.locator('#indices-market-summary .market-index-name')).toContainText('恒生指数')
  await page.reload()
  await expect(frame.getByRole('heading', { name: '中国香港', exact: true })).toBeVisible()
  await frame.locator('.headerBtn-q4dkGMX6').click()
  await frame.getByRole('dialog', { name: '选择国家/地区' }).getByRole('link', { name: '中国大陆', exact: true }).click()
  await expect(page).toHaveURL(/#\/markets\/china\/$/)
  await expect(frame.getByRole('heading', { name: '中国大陆', exact: true })).toBeVisible()
  await page.goBack()
  await expect(frame.getByRole('heading', { name: '中国香港', exact: true })).toBeVisible()
  await page.goForward()
  await expect(frame.getByRole('heading', { name: '中国大陆', exact: true })).toBeVisible()
  expect(markets).toContain('HKEX')
  expect(markets).toContain('CN')
  expect(markets.every(market => market === 'CN' || market === 'HKEX')).toBe(true)
})
