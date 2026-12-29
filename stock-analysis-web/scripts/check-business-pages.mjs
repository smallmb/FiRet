import assert from 'node:assert/strict';

// 通过 egolite 验证全部旧目录入口，确保迁移后仍由同一个 Vue 应用接管。
export async function checkBusinessPages(page, base = 'http://127.0.0.1:5174') {
  await page.goto(base + '/#/');
  await page.reload();
  await page.cdp('egoAutomated.disable'); await page.cdp('Runtime.enable'); await page.events();
  const response = await page.fetch('/replica-routes.json');
  const routes = typeof response.body === 'string' ? JSON.parse(response.body) : response.body;
  await page.waitForFunction(() => document.querySelector('[data-site-header]'));
  await page.evaluate(() => { window.__routeAudit = { header: document.querySelector('[data-site-header]'), origin: performance.timeOrigin }; });
  for (const path of ['/', ...routes, '/settings']) {
    await page.goto(base + '/#' + path);
    await page.waitForFunction(() => {
      if (document.querySelector('.route-loading')) return false;
      const target = new URL(location.hash.slice(1) || '/', location.origin).pathname;
      if (document.querySelector('[data-vue-page]')) return document.querySelector('[data-vue-page]')?.getAttribute('aria-busy') === 'false';
      if (target === '/settings') return Boolean(document.querySelector('.settings-page'));
      return document.querySelector('.native-page-host')?.getAttribute('aria-busy') === 'false'
        && document.querySelector('[data-native-page]:not(.preparing)')?.dataset.sourcePath === target
        || document.querySelector('#news-overview-page')?.getAttribute('aria-busy') === 'false'
        || Boolean(document.querySelector('table.screener-table[aria-busy="false"]'));
    }, undefined, { timeout: 60_000 });
    const state = await page.evaluate(() => {
      const surface = document.querySelector('[data-native-page]:not(.preparing)');
      const root = surface?.shadowRoot || document;
      const firstTitle = [...root.querySelectorAll('h1')].find(n => n.getBoundingClientRect().height > 0 && getComputedStyle(n).visibility === 'visible');
      const header = document.querySelector('.site-header-container');
      return { path: location.hash, error: document.querySelector('.native-error,.shell-error')?.textContent,
        sameHeader: window.__routeAudit.header === document.querySelector('[data-site-header]'), sameDocument: window.__routeAudit.origin === performance.timeOrigin,
        oldScripts: performance.getEntriesByType('resource').filter(r => r.name.includes('/static/js/')).map(r => r.name),
        text: (surface?.shadowRoot?.querySelector('.page-body') || document.querySelector('#news-overview-page') || document.querySelector('.route-content'))?.textContent.trim().length,
        headerPosition: getComputedStyle(header).position, backgrounds: [header, header.querySelector('.tv-header'), header.querySelector('.tv-header__inner')].map(n => getComputedStyle(n).backgroundColor),
        titleTop: firstTitle?.getBoundingClientRect().top, headerBottom: header.getBoundingClientRect().bottom,
        oldHeaderMask: Boolean(root.querySelector('.tv-header-promo-backdrop__layer')) };
    });
    assert.equal(state.error, undefined, path + ': ' + state.error);
    assert.equal(state.sameHeader, true, path); assert.equal(state.sameDocument, true, path);
    assert.deepEqual(state.oldScripts, [], path); assert.ok(state.text > 0, path);
    assert.equal(state.headerPosition, 'fixed', path); assert.deepEqual(state.backgrounds, Array(3).fill('rgba(0, 0, 0, 0)'), path);
    assert.equal(state.oldHeaderMask, false, path);
    if (state.titleTop != null) assert.ok(state.titleTop + 1 >= state.headerBottom - 10, path + ': 首屏标题被导航遮住 ' + state.titleTop);
    const errors = (await page.events()).filter(e => e.method === 'Runtime.exceptionThrown').map(e => e.params.exceptionDetails.exception?.description || e.params.exceptionDetails.text);
    assert.deepEqual(errors, [], path);
  }
  console.log(`全部 ${routes.length} 个旧目录入口、首页及设置页通过：透明常驻页头、标题避让、内容非空、无旧遮罩、旧脚本请求或未处理异常。`);
}
