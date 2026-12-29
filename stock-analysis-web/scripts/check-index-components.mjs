import assert from 'node:assert/strict';

// 使用真实行情与浏览器交互验证原生指数页，避免仅构建通过却出现布局或切换回退。
export async function checkIndexComponents(page, base = 'http://127.0.0.1:5174') {
  const ready = () => page.waitForFunction(() => {
    const path = new URL(location.hash.slice(1), location.origin).pathname;
    const name = path.includes('/quotes-') ? 'index-quotes' : 'index-overview';
    return !document.querySelector('.route-loading') && document.querySelector(`[data-vue-page="${name}"]`)?.getAttribute('aria-busy') === 'false';
  });
  await page.goto(base + '/#/markets/indices/quotes-cn/'); await ready();
  await page.evaluate(() => { window.__indexAudit = { header: document.querySelector('[data-site-header]'), origin: performance.timeOrigin }; });
  const quoteState = await page.evaluate(() => ({
    native: !document.querySelector('[data-native-page]'), regions: [...document.querySelectorAll('.iq-regions a')].map(n => n.textContent),
    symbols: [...document.querySelectorAll('[data-rowkey]')].map(n => n.dataset.rowkey),
    codeClipped: [...document.querySelectorAll('.tickerName-t7nCkzMw')].some(n => n.scrollWidth > n.clientWidth + 1),
    fonts: ['.iph-hero p', '.iph-mode-title', '.iq-region-heading h1', '.iq-views button', 'tbody td'].map(selector => {
      const style = getComputedStyle(document.querySelector(selector)); return [style.fontSize, style.fontWeight];
    }),
  }));
  assert.equal(quoteState.native, true); assert.deepEqual(quoteState.regions, ['中国大陆', '香港']);
  assert.ok(quoteState.symbols.length > 0 && quoteState.symbols.every(s => /^(SSE|SZSE|CSI|CNI|BSE):/.test(s)));
  assert.equal(quoteState.codeClipped, false);
  assert.deepEqual(quoteState.fonts, [['24px','600'],['56px','600'],['28px','600'],['16px','600'],['14px','400']]);
  await page.click('th >> nth=1');
  let prices = await page.evaluate(() => [...document.querySelectorAll('tbody tr')].map(n => Number(n.children[1].textContent.replaceAll(',', ''))));
  assert.deepEqual(prices, [...prices].sort((a,b) => b-a));
  await page.press('th >> nth=1', 'Enter');
  prices = await page.evaluate(() => [...document.querySelectorAll('tbody tr')].map(n => Number(n.children[1].textContent.replaceAll(',', ''))));
  assert.deepEqual(prices, [...prices].sort((a,b) => a-b));
  await page.click('#performance'); assert.equal(await page.evaluate(() => document.querySelectorAll('thead th').length), 10);
  await page.press('#performance', 'ArrowRight');
  assert.equal(await page.evaluate(() => document.querySelector('#technicals').getAttribute('aria-selected')), 'true');
  await page.click('.iq-regions a >> nth=1'); await ready();
  const hk = await page.evaluate(() => [...document.querySelectorAll('[data-rowkey]')].map(n => ({symbol:n.dataset.rowkey, text:n.firstElementChild.textContent})));
  assert.ok(hk.length > 0 && hk.every(n => n.symbol.startsWith('HKEX:') && !/标普|纳斯达克|道琼斯|日经/.test(n.text)));
  await page.click('.iph-mode-title button'); await page.click('#index-mode-menu a >> nth=0'); await ready();
  await page.waitForSelector('#china-index-map path');
  assert.equal(await page.evaluate(() => document.querySelectorAll('.io-index-row').length), 6);
  const mapBefore = await page.evaluate(() => document.querySelector('#china-index-map svg').getAttribute('viewBox'));
  await page.click('[aria-label="放大地图"]');
  assert.notEqual(await page.evaluate(() => document.querySelector('#china-index-map svg').getAttribute('viewBox')), mapBefore);
  // 通过公共菜单切换主题，再检查新组件、新闻与旧详情页，确保状态跨页一致。
  for (const mode of ['light', 'dark']) {
    await page.click('.js-header-user-menu-button >> nth=0'); await page.click('.replica-account-theme');
    await page.waitForFunction(mode => document.documentElement.dataset.theme === mode, mode);
    for (const path of ['/markets/indices/', '/markets/indices/quotes-cn/', '/news/', '/symbols/SSE-600519/']) {
      await page.goto(base + '/#' + path);
      await page.waitForFunction(path => {
        if (document.querySelector('.route-loading')) return false;
        if (path === '/news/') return document.querySelector('#news-overview-page')?.getAttribute('aria-busy') === 'false';
        if (path.startsWith('/symbols/')) return document.querySelector('[data-vue-page="stock"]')?.getAttribute('aria-busy') === 'false' || document.querySelector('.native-page-host')?.getAttribute('aria-busy') === 'false' && document.querySelector('[data-native-page]:not(.preparing)')?.dataset.sourcePath === path;
        const name = path.includes('/quotes-') ? 'index-quotes' : 'index-overview';
        return document.querySelector(`[data-vue-page="${name}"]`)?.getAttribute('aria-busy') === 'false';
      }, path);
      const colors = await page.evaluate(() => {
        const surface = document.querySelector('[data-native-page]:not(.preparing)');
        const root = surface?.shadowRoot || document;
        const node = root.querySelector('.native-stock-page,.sd-chart-panel,.index-overview-page,.index-quotes-page,#news-overview-page');
        return { body:getComputedStyle(document.body).backgroundColor, panel: node ? getComputedStyle(node).backgroundColor : '',
          sameHeader: window.__indexAudit.header === document.querySelector('[data-site-header]'), sameDocument:window.__indexAudit.origin === performance.timeOrigin };
      });
      assert.equal(colors.body, mode === 'dark' ? 'rgb(0, 0, 0)' : 'rgb(255, 255, 255)', path);
      if (colors.panel) assert.equal(colors.panel, colors.body, path);
      assert.equal(colors.sameHeader, true, path); assert.equal(colors.sameDocument, true, path);
    }
    await page.goto(base + '/#/markets/indices/'); await ready();
  }
  for (const width of [1440, 390]) {
    await page.cdp('Emulation.setDeviceMetricsOverride', { width, height:844, deviceScaleFactor:1, mobile:false });
    await page.goto(base + '/#/markets/indices/quotes-hk/'); await ready();
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false);
    await page.goto(base + '/#/markets/indices/'); await ready();
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false);
  }
  await page.cdp('Emulation.clearDeviceMetricsOverride');
  for (const path of ['/markets/indices/quotes-europe/', '/symbols/SPX/']) {
    await page.goto(base + '/#' + path);
    await page.waitForFunction(() => document.querySelector('.native-page-host')?.getAttribute('aria-busy') === 'false');
    assert.equal(await page.evaluate(() => location.hash.split('?')[0]), '#/404.html', path);
  }
  await page.goto(base + '/#/markets/indices/'); await ready();
  console.log('原生指数页通过：大陆/香港范围、排序、键盘切列、模式菜单、地图缩放、深浅主题跨页同步、窄屏边界与海外指数入口移除。');
}
