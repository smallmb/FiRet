import assert from 'node:assert/strict';

// 检查六类市场的胶囊和新闻内部滚动，使用真实浏览器布局及当前业务数据。
export async function checkNavigationLayouts(page, base = 'http://127.0.0.1:5174') {
  const ready = path => page.waitForFunction(path => document.querySelector('[data-vue-page]')?.getAttribute('aria-busy') === 'false' || document.querySelector('.native-page-host')?.getAttribute('aria-busy') === 'false'
    && document.querySelector('[data-native-page]:not(.preparing)')?.dataset.sourcePath === path, path);
  const waitTarget = edge => page.waitForFunction(edge => {
    const root = (document.querySelector('[data-native-page]:not(.preparing)')?.shadowRoot || document);
    const tabs = [...root.querySelectorAll('[data-section-tab]')];
    const tab = edge === 'first' ? tabs[0] : tabs.at(-1);
    const section = root.querySelector(`[data-an-section-id="${tab.dataset.sectionTab}"]`) || root.getElementById(tab.dataset.sectionTab);
    const offset = (parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--site-header-height')) || 64) + 93;
    const target = Math.min(Math.max(0, document.documentElement.scrollHeight - innerHeight), Math.max(0, section.getBoundingClientRect().top + scrollY - offset));
    return tab.getAttribute('aria-selected') === 'true' && Math.abs(scrollY - target) < 3;
  }, edge, { timeout: 12_000 });
  try {
    await page.cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
    for (const width of [1440, 390]) {
      for (const market of ['china', 'indices', 'currencies', 'futures', 'stocks-china', 'world-economy']) {
        const path = `/markets/${market}/`;
        await page.goto(base + '/#' + path); await ready(path);
        await page.cdp('Emulation.setDeviceMetricsOverride', { width, height: 844, deviceScaleFactor: 1, mobile: false });
        await page.evaluate(() => scrollTo(0, 700));
        await page.waitForFunction(() => getComputedStyle((document.querySelector('[data-native-page]:not(.preparing)')?.shadowRoot || document).querySelector('.container-sticky-ICFJVRVE')).opacity === '1');
        const box = await page.evaluate(() => {
          const root = (document.querySelector('[data-native-page]:not(.preparing)')?.shadowRoot || document);
          return { capsule: root.querySelector('.navigation-ICFJVRVE').getBoundingClientRect().toJSON(), count: root.querySelectorAll('[data-section-tab]').length,
            viewport: innerWidth, overflow: document.documentElement.scrollWidth > innerWidth + 1, headerBottom: document.querySelector('.site-header-container').getBoundingClientRect().bottom };
        });
        assert.ok(box.count >= 3, path); assert.equal(box.overflow, false, path);
        assert.ok(box.capsule.left >= 0 && box.capsule.right <= box.viewport + 1 && box.capsule.top >= box.headerBottom, path);
        await page.press('[data-section-tab][aria-selected="true"]', 'End'); await waitTarget('last');
        await page.press('[data-section-tab][aria-selected="true"]', 'Home'); await waitTarget('first');
        console.log(`${width}px ${path}：${box.count} 个分区，胶囊边界与首尾切换通过。`);
      }
    }
    // 单独覆盖未减少动态效果时的真实上下动画，避免只验证瞬时跳转。
    await page.cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'no-preference' }] });
    await page.goto(base + '/#/markets/china/'); await ready('/markets/china/');
    await page.evaluate(() => scrollTo(0, 700));
    await page.waitForFunction(() => getComputedStyle((document.querySelector('[data-native-page]:not(.preparing)')?.shadowRoot || document).querySelector('.container-sticky-ICFJVRVE')).opacity === '1');
    await page.click('[data-section-tab="economy"]');
    await page.waitForFunction(() => scrollY > 705);
    await waitTarget('last');
    await page.press('[data-section-tab][aria-selected="true"]', 'Home'); await waitTarget('first');

    await page.goto(base + '/#/news-flow/'); await ready('/news-flow/');
    await page.waitForSelector('.nf-news-row', { timeout: 30_000 });
    await page.click('.nf-news-row >> nth=0');
    await page.waitForFunction(() => {
      const reader = (document.querySelector('[data-native-page]:not(.preparing)')?.shadowRoot || document).querySelector('.nf-reader');
      return !reader.hidden && reader.scrollHeight > reader.clientHeight + 250;
    });
    await page.evaluate(() => { (document.querySelector('[data-native-page]:not(.preparing)')?.shadowRoot || document).querySelector('.nf-reader').scrollTop = 300; });
    await page.waitForFunction(() => document.querySelector('.site-header-container').style.getPropertyValue('--header-blur') === '24.0px');
    const reader = await page.evaluate(() => {
      const root = (document.querySelector('[data-native-page]:not(.preparing)')?.shadowRoot || document);
      return { top: root.querySelector('.nf-reader').getBoundingClientRect().top, toolbar: root.querySelector('.nf-reader-toolbar').getBoundingClientRect().top,
        header: document.querySelector('.site-header-container').getBoundingClientRect().bottom, windowScroll: scrollY };
    });
    assert.equal(reader.top, 0); assert.equal(reader.windowScroll, 0); assert.ok(Math.abs(reader.toolbar - reader.header) < 2);
    await page.goto(base + '/#/markets/indices/'); await ready('/markets/indices/');
    await page.waitForFunction(() => document.querySelector('.site-header-container').style.getPropertyValue('--header-blur') === '0.0px');
    console.log('真实滚动动画、阅读器背景延伸、工具栏避让、内部滚动模糊及换页恢复通过。');
  } finally {
    await page.cdp('Emulation.clearDeviceMetricsOverride');
    await page.cdp('Emulation.setEmulatedMedia', { features: [] });
  }
}
