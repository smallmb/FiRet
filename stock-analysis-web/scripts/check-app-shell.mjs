import assert from 'node:assert/strict';

// 在本机 egolite 验证常驻外壳、原生视图、新闻分区和失败恢复。
export async function checkAppShell(page) {
  const base = 'http://127.0.0.1:5174';
  const ready = () => page.waitForFunction(() => document.querySelector('[data-vue-page="news-flow"]')?.getAttribute('aria-busy') === 'false' || document.querySelector('.native-page-host')?.getAttribute('aria-busy') === 'false', undefined, { timeout: 45_000 });
  const newsReady = () => page.waitForSelector('#news-overview-page .no-card', { timeout: 30_000 });
  const assertHeader = async () => {
    const value = await page.evaluate(() => ({ same: window.__shellAudit.header === document.querySelector('[data-site-header]'), origin: performance.timeOrigin === window.__shellAudit.origin, count: document.querySelectorAll('[data-site-header]').length, frames: document.querySelectorAll('iframe').length }));
    assert.deepEqual(value, { same: true, origin: true, count: 1, frames: 0 });
  };
  await page.goto(base + '/#/markets/china/');
  await page.reload();
  await ready();
  await page.waitForFunction(() => document.documentElement.dataset.replicaInteractionsReady === 'true');
  await page.evaluate(() => { window.__shellAudit = { header: document.querySelector('[data-site-header]'), origin: performance.timeOrigin }; });
  await page.cdp('Network.enable');
  try {
    await page.cdp('Network.emulateNetworkConditions', { offline: false, latency: 700, downloadThroughput: -1, uploadThroughput: -1 });
    await page.click('[data-main-menu-root-track-id="stocks"]');
    const during = await page.evaluate(() => ({ busy: document.querySelector('.native-page-host')?.getAttribute('aria-busy'), previous: document.querySelector('[data-native-page]:not(.preparing)')?.dataset.sourcePath, visible: getComputedStyle(document.querySelector('[data-site-header]')).visibility }));
    assert.deepEqual(during, { busy: 'true', previous: '/markets/china/', visible: 'visible' });
    await assertHeader();
    await page.click('[data-main-menu-root-track-id="markets"]');
    await ready();
    await page.click('[data-main-menu-root-track-id="stocks"]');
  } finally {
    await page.cdp('Network.emulateNetworkConditions', { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
  }
  await ready();
  await page.click('[data-main-menu-root-track-id="news"]');
  await newsReady();
  await assertHeader();
  const theme = await page.evaluate(() => ({ bg: getComputedStyle(document.querySelector('#news-overview-page')).backgroundColor, header: getComputedStyle(document.querySelector('[data-site-header]')).backgroundColor, underline: [...document.querySelectorAll('.site-header-container a')].some(a => getComputedStyle(a).textDecorationLine.includes('underline')), capsule: document.querySelector('.news-section-navigation').getBoundingClientRect().height }));
  assert.equal(theme.bg, 'rgb(0, 0, 0)'); assert.equal(theme.header, 'rgba(0, 0, 0, 0)'); assert.equal(theme.underline, false); assert.ok(theme.capsule < 70);
  console.log('已验证慢加载保留旧内容、快速切页、页头和顶层文档保持、纯黑背景及无下划线。');

  await page.click('#no-section-tab-source');
  await page.waitForFunction(() => Math.abs(document.querySelector('#top_providers').getBoundingClientRect().top - (document.querySelector('.site-header-container').getBoundingClientRect().height + 76)) < 3);
  assert.equal(await page.evaluate(() => document.querySelector('#no-section-tab-source').getAttribute('aria-selected')), 'true');
  await page.click('#no-section-tab-market');
  await page.waitForFunction(() => Math.abs(document.querySelector('#news_markets').getBoundingClientRect().top - (document.querySelector('.site-header-container').getBoundingClientRect().height + 76)) < 3);
  await page.press('#no-section-tab-market', 'End');
  await page.waitForFunction(() => document.querySelector('#no-section-tab-source').getAttribute('aria-selected') === 'true');
  console.log('已验证胶囊上下滚动定位、选中项与键盘切换。');

  await page.click('#no-market-tab-1');
  await page.waitForFunction(() => document.querySelector('#no-market-tab-1')?.getAttribute('aria-selected') === 'true');
  assert.match(await page.url(), /market=stocks/);
  await page.press('#no-market-tab-1', 'ArrowRight');
  await page.waitForFunction(() => document.querySelector('#no-market-tab-2')?.getAttribute('aria-selected') === 'true');
  await page.click('#no-source-tab-1');
  await page.waitForFunction(() => document.querySelector('#no-source-tab-1')?.getAttribute('aria-selected') === 'true');
  const providers = await page.evaluate(() => ({ selected: document.querySelector('#no-source-tab-1 .tabContent-RKKTRhZ6').textContent, rows: [...document.querySelectorAll('#top_providers .no-provider')].map(x => x.textContent) }));
  assert.ok(providers.rows.length); assert.ok(providers.rows.every(name => name === providers.selected || name.startsWith(providers.selected + ' · 同题合并')));
  const article = await page.evaluate(() => document.querySelector('#top_providers [data-qa-id="news-headline-title"]').textContent);
  await page.click('#top_providers .no-card >> nth=0');
  await ready();
  await page.waitForFunction(() => Boolean((document.querySelector('.native-news-flow') || document.querySelector('[data-native-page]')?.shadowRoot)?.querySelector('.nf-reader h2')?.textContent), undefined, { timeout: 30_000 });
  const reader = await page.evaluate(() => { const root = document.querySelector('.native-news-flow') || document.querySelector('[data-native-page]').shadowRoot; window.__readerSurface = root; return { title: root.querySelector('.nf-reader h2').textContent, bg: getComputedStyle(root.querySelector('.nf-reader')).backgroundColor, header: root.querySelector('.tv-header') }; });
  assert.equal(reader.title, article); assert.equal(reader.bg, 'rgb(0, 0, 0)'); assert.equal(reader.header, null);
  await page.click('.nf-news-row >> nth=1');
  await page.waitForFunction(() => (document.querySelector('.native-news-flow') || document.querySelector('[data-native-page]')?.shadowRoot)?.querySelector('.nf-news-row[aria-pressed="true"]'));
  assert.equal(await page.evaluate(() => window.__readerSurface === (document.querySelector('.native-news-flow') || document.querySelector('[data-native-page]').shadowRoot)), true);
  await assertHeader();
  await page.evaluate(() => history.back());
  await newsReady();
  await assertHeader();
  console.log('已验证新闻分类、来源筛选、文章阅读、同一视图内切换文章及历史恢复。');

  try {
    await page.cdp('Network.setBlockedURLs', { urls: ['*api/v1/news'] });
    await page.click('[data-main-menu-root-track-id="markets"]'); await ready();
    await page.click('[data-main-menu-root-track-id="news"]'); await newsReady();
    assert.match(await page.evaluate(() => document.querySelector('.no-preview-note').title), /本地历史快照/);
    await page.cdp('Network.setBlockedURLs', { urls: ['*api/v1/news', '*news-preview.json'] });
    await page.click('[data-main-menu-root-track-id="markets"]'); await ready();
    await page.click('[data-main-menu-root-track-id="news"]');
    await page.waitForSelector('.no-retry', { timeout: 30_000 });
    await assertHeader();
  } finally { await page.cdp('Network.setBlockedURLs', { urls: [] }); }
  await page.click('.no-retry >> nth=0'); await newsReady();
  console.log('已验证历史来源标注、接口与样本失败提示及恢复重试。');

  await page.click('[data-main-menu-root-track-id="markets"]'); await ready();
  try {
    await page.cdp('Network.setBlockedURLs', { urls: ['*native-page:*yield-curves*', '*native-page%3A*yield-curves*'] });
    await page.evaluate(() => { location.hash = '/yield-curves/'; });
    await page.waitForSelector('.native-error', { timeout: 30_000 });
    assert.equal(await page.evaluate(() => document.querySelector('[data-native-page]:not(.preparing)').dataset.sourcePath), '/markets/china/');
    await assertHeader();
  } finally { await page.cdp('Network.setBlockedURLs', { urls: [] }); }
  await page.click('.native-error button'); await ready();
  assert.equal(await page.evaluate(() => document.querySelector('[data-native-page]:not(.preparing)').dataset.sourcePath), '/yield-curves/');
  await assertHeader();
  await page.click('[data-main-menu-root-track-id="news"]'); await newsReady();
  console.log('公共布局回归通过：全程无 iframe，页面失败保留原内容并支持重试。');
}
