import { expect, test } from './fixtures'
import type { Page, Locator, APIRequestContext } from '@playwright/test'

const route = '**/api/v1/market/breadth?market=CN'
const chartSelector = '.firet-g2-high-low[data-g2-ready="true"]'
async function realPayload(request: APIRequestContext) {
  let payload: any
  await expect.poll(async () => {
    try {
      const response=await request.get('http://127.0.0.1:8000/api/v1/market/breadth?market=CN')
      if(response.ok()){payload=await response.json();return Boolean(payload?.data?.chart?.length)}
    } catch {}
    return false
  },{timeout:15000}).toBeTruthy()
  return payload
}
async function hoverPeriod(page: Page, chart: Locator, index: number) {
  await chart.scrollIntoViewIfNeeded()
  const box = (await chart.boundingBox())!
  await page.mouse.move(box.x + 48 + (box.width - 108) * (index + 0.5) / 4, box.y + 90)
}

test('行情未就绪时不展示原网页样例广度', async ({ page }) => {
  await page.route(route, r => r.fulfill({status:503,body:'未就绪'}))
  await page.goto('/#/markets/china/')
  const widget = page.locator('[data-native-page]:not(.preparing)').locator('[data-an-widget-id="market-breadth"]')
  await expect(widget.locator('.content-W09HHIXm')).toHaveCSS('visibility','hidden')
})

test('G2 双轴图使用真实接口数值，保留定义提示及历史覆盖', async ({ page, request }) => {
  const payload=await realPayload(request)
  await page.route(route,r=>r.fulfill({json:payload}))
  await page.setViewportSize({width:1600,height:1000})
  await page.goto('/#/markets/china/')
  const frame=page.locator('[data-native-page]:not(.preparing)')
  const widget=frame.locator('[data-an-widget-id="market-breadth"]')
  const chart=frame.locator(chartSelector)
  await expect(chart).toBeVisible()
  await expect(widget.locator('[data-qa-id="market-breadth-ad-ratio-value"]')).toHaveText(payload.data.metrics.ad_ratio.toFixed(2))
  await expect(chart.locator('canvas')).toHaveCount(1)
  await expect(widget.locator('.column-V_En3Xtx')).toHaveCount(0)
  expect(await chart.evaluate(e=>Boolean((e.ownerDocument.defaultView as any).G2?.Chart))).toBeTruthy()
  await hoverPeriod(page,chart,0)
  const tip=frame.locator('.firet-g2-breadth-tooltip')
  await expect(tip).toBeVisible()
  await expect(tip).toContainText(payload.data.chart[0].newHigh.toLocaleString('zh-CN'))
  await expect(tip).toContainText(payload.data.chart[0].newLow.toLocaleString('zh-CN'))
  await expect(tip).toContainText('历史覆盖')
  const hint=widget.locator('[data-qa-id="market-breadth-highs-lows"] .hint-ZGkLAZ86')
  await hint.hover()
  await expect(tip).toBeHidden()
  await expect(frame.locator('.market-breadth-tooltip')).toHaveText('显示定义')
  await hoverPeriod(page,chart,2)
  await expect(frame.locator('.market-breadth-tooltip')).toHaveCount(0)
  await expect(tip).toContainText(payload.data.chart[2].label)
  await page.mouse.move(0,0)
  await expect(tip).toBeHidden()
})

test('刷新数据不会重新打开已关闭提示，重新悬停使用新值', async ({page,request})=>{
  const payload=await realPayload(request)
  await page.clock.install()
  await page.route(route,r=>r.fulfill({json:payload}))
  await page.goto('/#/markets/china/')
  const frame=page.locator('[data-native-page]:not(.preparing)')
  const chart=frame.locator(chartSelector)
  const tip=frame.locator('.firet-g2-breadth-tooltip')
  await expect(chart).toBeVisible()
  await hoverPeriod(page,chart,0)
  await expect(tip).toBeVisible()
  await page.mouse.move(0,0)
  await expect(tip).toBeHidden()
  payload.data.chart[0].newHigh+=7
  await page.clock.fastForward(31000)
  await expect(tip).toBeHidden()
  await expect(chart).toBeVisible()
  await hoverPeriod(page,chart,0)
  await expect(tip).toContainText(payload.data.chart[0].newHigh.toLocaleString('zh-CN'))
})

test('快速切换、绘图区空白、滚动、Escape、resize 和软导航关闭提示', async ({page})=>{
  await page.setViewportSize({width:1440,height:900})
  await page.goto('/#/markets/china/')
  const frame=page.locator('[data-native-page]:not(.preparing)')
  const chart=frame.locator(chartSelector)
  const tip=frame.locator('.firet-g2-breadth-tooltip')
  await expect(chart).toBeVisible()
  for(let i=0;i<4;i++){
    await hoverPeriod(page,chart,i)
    await expect(tip).toBeVisible()
    await expect(tip).toContainText(['1周','1个月','3个月','1年'][i])
    await expect(tip).toHaveCount(1)
  }
  const box=(await chart.boundingBox())!
  await page.mouse.move(box.x+10,box.y+10)
  await expect(tip).toBeHidden()
  await hoverPeriod(page,chart,1)
  await expect(tip).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(tip).toBeHidden()
  await hoverPeriod(page,chart,2)
  await expect(tip).toBeVisible()
  await chart.dispatchEvent('wheel')
  await expect(tip).toBeHidden()
  await hoverPeriod(page,chart,3)
  await expect(tip).toBeVisible()
  await page.setViewportSize({width:1360,height:850})
  await expect(tip).toBeHidden()
  await hoverPeriod(page,chart,1)
  await expect(tip).toBeVisible()
  await chart.evaluate(node=>node.ownerDocument.defaultView!.dispatchEvent(new Event('firet:dismiss-transient-overlays')))
  await expect(tip).toBeHidden()
})

test('暗色主题更新后继续渲染且无旧提示框',async({page})=>{
  await page.goto('/#/markets/china/')
  const frame=page.locator('[data-native-page]:not(.preparing)')
  const chart=frame.locator(chartSelector)
  const tip=frame.locator('.firet-g2-breadth-tooltip')
  await expect(chart).toBeVisible()
  await hoverPeriod(page,chart,0)
  await expect(tip).toBeVisible()
  await frame.locator('.page-document').evaluate(node=>{node.dataset.theme='dark';node.classList.remove('theme-light');node.classList.add('theme-dark')})
  await expect(tip).toBeHidden()
  await expect(chart).toBeVisible()
  await chart.screenshot({path:'../.runtime/g2-breadth-dark-verified.png'})
  await hoverPeriod(page,chart,1)
  await expect(tip).toBeVisible()
})


test('四个定义提示跟随问号，鼠标离开和刷新后不留浮层', async ({page,request})=>{
  const payload=await realPayload(request)
  await page.route(route,r=>r.fulfill({json:payload}))
  await page.clock.install()
  await page.setViewportSize({width:1600,height:1000})
  await page.goto('/#/markets/china/')
  const frame=page.locator('[data-native-page]:not(.preparing)')
  const widget=frame.locator('[data-an-widget-id="market-breadth"]')
  const hints=widget.locator('.hint-ZGkLAZ86[data-breadth-tooltip]')
  const tip=frame.locator('.market-breadth-tooltip')
  await expect(hints).toHaveCount(4)
  for(let i=0;i<4;i++){
    const hint=hints.nth(i)
    await hint.hover()
    await expect(tip).toHaveCount(1)
    await expect(tip).toBeVisible()
    await expect(hint.locator('.market-breadth-tooltip')).toHaveCount(1)
    const anchorBox=(await hint.boundingBox())!
    const tipBox=(await tip.boundingBox())!
    expect(Math.abs(tipBox.x+tipBox.width/2-anchorBox.x-anchorBox.width/2)).toBeLessThan(2)
    expect(tipBox.y+tipBox.height).toBeLessThan(anchorBox.y)
    // Move onto the tooltip's former position, not only to a distant location.
    await page.mouse.move(tipBox.x+tipBox.width/2,tipBox.y+tipBox.height/2)
    await expect(tip).toHaveCount(0)
    await expect(hint).not.toHaveAttribute('aria-describedby', 'firet-market-breadth-tooltip')
  }
  await hints.first().hover()
  await expect(tip).toBeVisible()
  await page.mouse.move(0,0)
  await expect(tip).toHaveCount(0)
  await page.clock.fastForward(31000)
  await expect(tip).toHaveCount(0)
  await hints.nth(1).hover()
  await expect(tip).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(tip).toHaveCount(0)
  await hints.nth(2).hover()
  await expect(tip).toBeVisible()
  await hints.nth(2).dispatchEvent('wheel')
  await expect(tip).toHaveCount(0)
  await hints.nth(3).hover()
  await expect(tip).toBeVisible()
  await page.mouse.move(0,0)
  await expect(tip).toHaveCount(0)
})
