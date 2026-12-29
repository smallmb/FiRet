import { expect, test } from './fixtures'

// 页面使用隔离的测试推送源，证券样本不会写入数据库。
test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    // 直接记录画布绘制文字，核验最新价格和时间轴，而非只检查 DOM 数据条数。
    const drawText = CanvasRenderingContext2D.prototype.fillText
    CanvasRenderingContext2D.prototype.fillText = function (text, x, y, ...rest) {
      const canvas = this.canvas as HTMLCanvasElement & { drawnText?: { text: string; x: number }[] }
      canvas.drawnText = [...(canvas.drawnText || []).slice(-60), { text: String(text), x }]
      return drawText.call(this, text, x, y, ...rest)
    }
    const streams: EventTarget[] = []
    class TestEventSource extends EventTarget {
      url: string
      constructor(url: string) { super(); this.url = url; streams.push(this) }
      close() { streams.splice(streams.indexOf(this), 1) }
    }
    Object.assign(window, { EventSource: TestEventSource, testIntradayStreams: streams })
  })
  await page.route('**/api/v1/market/indices?**', route => route.fulfill({ json: { data_mode: 'live', data: { indices: [{ symbol: 'SSE:000001', name: '上证综合指数', price: 3685.33, change_percent: -2 }] } } }))
  await page.route('**/api/v1/stocks/quotes?**', route => route.fulfill({ json: { data_mode: 'live', data: { items: [] } } }))
  await page.route('**/api/v1/market/movers?**', route => route.fulfill({ json: { data_mode: 'live', data: { gainers: [], losers: [] } } }))
})

const minute = (time: string, close = 3685.33) => ({ time, open: close - 1, high: close + 1, low: close - 2, close, volume: 100 })
const previous = () => ({ data_mode: 'live', provider: '本地测试数据库', as_of: '2026-11-05T14:04:00+08:00', data: {
  symbol: 'SSE:000001', interval: '1m', timezone: 'Asia/Shanghai', requested_date: '2026-11-06', session_date: '2026-11-05',
  display_mode: 'previous_session', next_open_at: '2026-11-06T09:30:00+08:00',
  active_session: { name: 'afternoon', start: '13:00', end: '15:00' },
  bars: [minute('2026-11-05T14:03:00+08:00'), minute('2026-11-05T14:04:00+08:00', 3686)], whitespace: [],
} })

test('开盘前显示上一时段，开盘后清空，收到新增分钟后自动绘制', async ({ page }) => {
  await page.clock.install({ time: new Date('2026-11-06T09:20:00+08:00') })
  await page.route(/\/api\/v1\/(?:market\/indices|stocks)\/[^/]+\/bars\?/, route => route.fulfill({ json: previous() }))
  await page.goto('/#/markets/')
  const frame = page.locator('[data-native-page]:not(.preparing)'), summary = frame.locator('#indices-market-summary')
  await expect(summary).toHaveAttribute('data-points', '2')
  await expect(summary.locator('.replica-chart-data-note')).toContainText('上一交易时段')
  await page.clock.fastForward(10 * 60 * 1000 + 1000)
  await expect(summary).toHaveAttribute('data-points', '0')
  await expect(summary.locator('.market-index-empty')).not.toBeVisible()
  const payload = { ...previous(), data: { ...previous().data, session_date: '2026-11-06', display_mode: 'today', active_session: { name: 'morning', start: '09:30', end: '11:30' }, bars: [minute('2026-11-06T09:30:00+08:00')] } }
  await frame.locator('.page-document').evaluate((_node, payload) => {
    const streams = (window as unknown as { testIntradayStreams: (EventTarget & { url: string })[] }).testIntradayStreams
    streams.find(stream => stream.url.includes('kind=index'))!.dispatchEvent(new MessageEvent('snapshot', { data: JSON.stringify(payload) }))
  }, payload)
  await expect(summary).toHaveAttribute('data-points', '1')
  // 首根分钟到达时，价格轴必须已经真正绘制文字，不能只有一个空画布。
  await expect.poll(() => summary.locator('.market-index-plot').evaluate(host => {
    const axis = host.querySelector<HTMLCanvasElement>('table tr td:last-child canvas')!
    const pixels = axis.getContext('2d')!.getImageData(0, 0, axis.width, axis.height).data
    let ink = 0
    for (let i = 0; i < pixels.length; i += 4) if (pixels[i]! < 150 && pixels[i + 1]! < 150 && pixels[i + 2]! < 150 && pixels[i + 3]! > 0) ink++
    return ink
  })).toBeGreaterThan(50)
  // 跳空低开后的时段上涨应使用绿色曲线和价格标签，不能直接套用卡片日涨跌颜色。
  await expect.poll(() => summary.locator('.market-index-plot').evaluate(host => {
    const axis = host.querySelector<HTMLCanvasElement>('table tr td:last-child canvas')!
    const p = axis.getContext('2d')!.getImageData(0, 0, axis.width, axis.height).data
    let green = 0
    for (let i = 0; i < p.length; i += 4) if (p[i + 1]! > p[i]! + 30 && p[i + 1]! > p[i + 2]! + 10 && p[i + 3]! > 0) green++
    return green
  })).toBeGreaterThan(100)
  await page.clock.fastForward(60_000)
  payload.data.bars = [minute('2026-11-06T09:31:00+08:00', 3687.13)]
  await frame.locator('.page-document').evaluate((_node, payload) => {
    const streams = (window as unknown as { testIntradayStreams: (EventTarget & { url: string })[] }).testIntradayStreams
    streams.find(stream => stream.url.includes('kind=index'))!.dispatchEvent(new MessageEvent('update', { data: JSON.stringify(payload) }))
  }, payload)
  await expect(summary).toHaveAttribute('data-points', '2')
  // 未来留白转为成交分钟后，纵轴必须绘制最新价，不能仍停在前一根价格。
  await expect.poll(() => summary.locator('.market-index-plot').evaluate(host => {
    const axis = host.querySelector('table tr td:last-child canvas') as HTMLCanvasElement & { drawnText?: { text: string }[] }
    return axis.drawnText?.some(item => item.text === '3,687.13') || false
  })).toBe(true)
  await summary.getByRole('button', { name: '显示深证成指图表' }).click()
  await expect.poll(() => frame.locator('.page-document').evaluate(() => (window as unknown as { testIntradayStreams: { url: string }[] }).testIntradayStreams.filter(stream => stream.url.includes('kind=index')).length)).toBe(1)
})

test('悬停气泡采用原站字号与完整日期，价格轴在改变窗口后仍位于图内', async ({ page }) => {
  await page.clock.install({ time: new Date('2026-11-06T09:20:00+08:00') })
  const payload = previous()
  payload.data.bars = Array.from({ length: 121 }, (_, index) => minute(`2026-11-05T${13 + Math.floor(index / 60)}:${String(index % 60).padStart(2, '0')}:00+08:00`, 3680 + Math.sin(index / 10) * 3))
  await page.route(/\/api\/v1\/(?:market\/indices|stocks)\/[^/]+\/bars\?/, route => route.fulfill({ json: payload }))
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/#/markets/')
  const frame = page.locator('[data-native-page]:not(.preparing)'), summary = frame.locator('#indices-market-summary'), plot = summary.locator('.market-index-plot')
  await expect(summary).toHaveAttribute('data-points', '121')
  await frame.locator('.page-document').evaluate((_node, payload) => {
    const streams = (window as unknown as { testIntradayStreams: (EventTarget & { url: string })[] }).testIntradayStreams
    streams.find(stream => stream.url.includes('kind=index'))!.dispatchEvent(new MessageEvent('snapshot', { data: JSON.stringify(payload) }))
  }, payload)
  await plot.scrollIntoViewIfNeeded()
  const bounds = (await plot.boundingBox())!
  await page.mouse.move(bounds.x + bounds.width * 0.5, bounds.y + 100)
  const tooltip = summary.getByRole('tooltip')
  await expect(tooltip).toBeVisible()
  await expect(tooltip).toContainText('2026年11月5日')
  await expect(tooltip).toContainText('UTC+8')
  await expect(tooltip).toHaveCSS('background-color', 'rgb(48, 48, 48)')
  await expect(tooltip).toHaveCSS('border-radius', '6px')
  await expect(tooltip.locator('strong')).toHaveCSS('font-size', '12px')
  await expect(summary.locator('.tv-chart-hover-line')).toBeVisible()
  await expect(summary.locator('.tv-chart-hover-marker')).toBeVisible()
  // 鼠标静止时收到已悬停分钟的价格修订，气泡也必须保持可见并更新。
  const selectedTime = (await tooltip.locator('.tv-chart-tooltip-time').innerText()).match(/(\d{2}:\d{2})/)![1]
  await frame.locator('.page-document').evaluate((_node, update) => {
    const streams = (window as unknown as { testIntradayStreams: (EventTarget & { url: string })[] }).testIntradayStreams
    streams.find(stream => stream.url.includes('kind=index'))!.dispatchEvent(new MessageEvent('update', { data: JSON.stringify(update) }))
  }, { ...payload, data: { ...payload.data, bars: [minute(`2026-11-05T${selectedTime}:00+08:00`, 3688.88)] } })
  await expect(tooltip).toBeVisible()
  await expect(tooltip.locator('strong')).toHaveText('3,688.88')
  await page.screenshot({ path: test.info().outputPath('intraday-tooltip.png') })
  for (const width of [1076, 1920, 1440]) {
    await page.setViewportSize({ width, height: 900 })
    await expect.poll(() => plot.evaluate(host => {
      const table = host.querySelector('table')!, rightAxis = table.querySelector('tr')!.lastElementChild!
      const hostBounds = host.getBoundingClientRect(), axis = rightAxis.getBoundingClientRect()
      return Math.abs(axis.right - hostBounds.right) < 2 && Math.abs(table.getBoundingClientRect().width - hostBounds.width) < 2
    })).toBe(true)
  }
})

test('未选中指数独立更新红绿涨跌，切换图表读取各自序列', async ({ page }) => {
  await page.clock.install({ time: new Date('2026-11-06T09:40:00+08:00') })
  let refreshed = false
  await page.route('**/api/v1/market/indices?**', route => route.fulfill({ json: { data_mode: 'live', data: { indices: [
    { symbol: 'SSE:000001', price: 102, change_percent: -1 },
    { symbol: 'SZSE:399001', price: refreshed ? 1004.25 : 1000, change_percent: refreshed ? -2 : 1 },
    { symbol: 'SZSE:399106', price: refreshed ? 201 : 200, change_percent: refreshed ? 0.5 : -0.5 },
  ] } } }))
  const values: Record<string, number[]> = { 'SSE:000001': [100, 105, 102], 'SZSE:399001': [1000, 990, 1004.25], 'SZSE:399106': [200, 203, 201] }
  await page.route(/\/api\/v1\/market\/indices\/[^/]+\/bars\?/, route => {
    const symbol = decodeURIComponent(new URL(route.request().url()).pathname.split('/').at(-2)!)
    return route.fulfill({ json: { data_mode: 'live', data: { ...previous().data, symbol, session_date: '2026-11-06', display_mode: 'today',
      active_session: { name: 'morning', start: '09:30', end: '11:30' },
      bars: (values[symbol] || []).map((close, i) => minute(`2026-11-06T09:${31 + i}:00+08:00`, close)),
    } } })
  })
  await page.goto('/#/markets/')
  const summary = page.locator('[data-native-page]:not(.preparing)').locator('#indices-market-summary')
  const sh = summary.locator('[data-symbol="SSE:000001"].market-index-card')
  const sz = summary.locator('[data-symbol="SZSE:399001"].market-index-card')
  const composite = summary.locator('[data-symbol="SZSE:399106"].market-index-card')
  await expect(summary).toHaveAttribute('data-points', '3')
  await expect(sz.locator('.market-index-price')).toHaveText('1,000.00')
  await expect(sz.locator('.market-index-change')).toHaveCSS('color', 'rgb(242, 54, 69)')
  refreshed = true
  await page.clock.fastForward(3001)
  await expect(sz.locator('.market-index-price')).toHaveText('1,004.25')
  await expect(sz.locator('.market-index-change')).toHaveCSS('color', 'rgb(8, 153, 129)')
  await expect(composite.locator('.market-index-price')).toHaveText('201.00')
  await expect(composite.locator('.market-index-change')).toHaveCSS('color', 'rgb(242, 54, 69)')
  await expect(sh.locator('button')).toHaveAttribute('aria-pressed', 'true')
  await expect(summary).toHaveAttribute('data-symbol', 'SSE:000001')
  // 实际画布价格必须随标的切换改变，且返回第一张时恢复第一张自己的曲线。
  for (const [name, symbol, price] of [['显示深证成指图表', 'SZSE:399001', '1,004.25'], ['显示上证综合指数图表', 'SSE:000001', '102.00']]) {
    await summary.getByRole('button', { name: name! }).click()
    await expect(summary).toHaveAttribute('data-symbol', symbol!)
    await expect.poll(() => summary.locator('.market-index-plot').evaluate((host, price) => {
      const axis = host.querySelector('table tr td:last-child canvas') as HTMLCanvasElement & { drawnText?: { text: string }[] }
      return axis.drawnText?.slice(-12).some(item => item.text === price) || false
    }, price)).toBe(true)
  }
})
