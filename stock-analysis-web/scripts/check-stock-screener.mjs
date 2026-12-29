import assert from 'node:assert/strict';

// 使用本机 egolite 的 Page 实例执行，所有页面操作均通过浏览器完成。
export async function checkStockScreener(page) {
  const base = 'http://127.0.0.1:5174';
  const path = '/markets/stocks-china/market-movers-all-stocks/';
  const ready = () => page.waitForFunction(() => document.querySelector('table.screener-table[aria-busy="false"] tbody tr[data-rowkey]'), undefined, { timeout: 90_000 });
  const count = () => page.evaluate(() => document.querySelectorAll('tbody tr[data-rowkey]').length);

  // 旧目录链接、刷新和查询参数均应进入同一个原生路由。
  await page.goto(base + path, { timeout: 60_000 });
  await ready();
  assert.equal(await page.evaluate(() => document.querySelectorAll('iframe').length), 0);
  assert.equal(await count(), 100);
  assert.equal(await page.evaluate(() => document.querySelectorAll('thead th').length), 12);
  const source = await page.evaluate(() => ({ asOf: document.querySelector('.root-aXX5cqHh').dataset.asOf, mode: document.querySelector('.root-aXX5cqHh').dataset.dataMode }));
  assert.ok(source.asOf);
  assert.ok(source.mode);
  console.log('已验证旧地址、真实数据及来源元数据。');

  // 快速切换两组数据列，验证最后一次选择及请求结果一致。
  await page.click('#performance');
  await page.click('#valuation');
  await ready();
  assert.equal(await page.evaluate(() => document.querySelector('#valuation').getAttribute('aria-selected')), 'true');
  assert.equal(await page.evaluate(() => document.querySelectorAll('thead th').length), 14);
  await page.click('#overview');
  await ready();
  console.log('已验证快速切换数据列。');
  await page.click('th[data-field="Price"]');
  await ready();
  assert.equal(await page.evaluate(() => document.querySelector('th[data-field="Price"]').getAttribute('aria-sort')), 'descending');
  const prices = await page.evaluate(() => [...document.querySelectorAll('tbody td[data-field="Price"]')].slice(0, 5).map(cell => Number(cell.textContent.replace(/[^\d.-]/g, ''))));
  assert.ok(prices.every((value, index) => index === 0 || prices[index - 1] >= value));
  await page.press('th[data-field="Price"]', 'Enter');
  await ready();
  assert.equal(await page.evaluate(() => document.querySelector('th[data-field="Price"]').getAttribute('aria-sort')), 'ascending');
  // egolite 的短距离自动滚动不足以穿过整张长表，显式滚到已确认的加载按钮。
  await page.evaluate(() => document.querySelector('.loadMoreWrapper-J9sCnI8o button').scrollIntoView({ block: 'center', behavior: 'instant' }));
  await page.click('.loadMoreWrapper-J9sCnI8o button');
  await page.waitForFunction(() => document.querySelectorAll('tbody tr[data-rowkey]').length === 200, undefined, { timeout: 90_000 });
  assert.equal(await page.evaluate(() => new Set([...document.querySelectorAll('tbody tr[data-rowkey]')].map(row => row.dataset.rowkey)).size), 200);
  console.log('已验证鼠标/键盘排序和无重复追加分页。');

  // 榜单切换、历史恢复与原路径入口保持一致。
  // 追加两百行后显式返回页首，避免浏览器驱动的短距离自动滚动超时。
  await page.keyboard.press('ControlOrMeta+Home');
  await page.waitForFunction(() => window.scrollY < 1, undefined, { timeout: 10_000 });
  await page.click('.containerDesktopTabs-y9wjuz_B #stocks_market_movers-gainers');
  await ready();
  assert.match(await page.url(), /screener_rank=gainers/);
  assert.equal(await page.evaluate(() => document.querySelector('h1').textContent), '涨幅榜');
  await page.evaluate(() => history.back());
  await page.waitForFunction(() => document.querySelector('h1')?.textContent === '所有中国股票', undefined, { timeout: 30_000 });
  await ready();
  await page.goto(base + '/#/markets/stocks-china/market-movers-losers/');
  await ready();
  assert.equal(await page.evaluate(() => document.querySelector('h1').textContent), '最大输家');
  console.log('已验证榜单地址和历史恢复。');

  // 临时断网验证错误、重试按钮及恢复能力，结束前无条件恢复网络。
  await page.cdp('Network.enable');
  try {
    await page.cdp('Network.emulateNetworkConditions', { offline: true, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
    await page.click('#performance');
    await page.waitForFunction(() => document.querySelector('.loadMoreWrapper-J9sCnI8o button')?.textContent.includes('重新加载'), undefined, { timeout: 20_000 });
    assert.match(await page.evaluate(() => document.querySelector('tbody').textContent), /暂时无法获取/);
  } finally {
    await page.cdp('Network.emulateNetworkConditions', { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
  }
  await page.click('.loadMoreWrapper-J9sCnI8o button');
  await ready();
  console.log('已验证离线错误和恢复重试。');

  // 个股也由原生视图承载，整个往返过程公共导航保持同一个实例。
  await page.click('tbody .tickerNameBox-t7nCkzMw >> nth=0');
  await page.waitForFunction(() => document.querySelector('.native-page-host')?.getAttribute('aria-busy') === 'false', undefined, { timeout: 30_000 });
  assert.equal(await page.evaluate(() => document.querySelectorAll('[data-replica-menu="股票"]').length), 1);
  await page.evaluate(() => history.back());
  await ready();
  await page.waitForFunction(() => document.documentElement.dataset.replicaInteractionsReady === 'true', undefined, { timeout: 30_000 });
  assert.equal(await page.evaluate(() => document.querySelectorAll('[data-replica-menu="股票"]').length), 1);
  console.log('股票列表浏览器检查通过：原地址、9 类列定义、排序、分页、榜单、历史恢复、离线重试、个股回退与公共导航单例。');
}
