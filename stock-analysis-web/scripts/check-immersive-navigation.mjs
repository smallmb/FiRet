import assert from 'node:assert/strict';

// 使用 egolite 检查真实窗口滚动、玻璃导航与 Shadow DOM 内的市场胶囊。
export async function checkImmersiveNavigation(page, base = 'http://127.0.0.1:5174') {
  await page.goto(base + '/#/markets/china/');
  await page.reload();
  await page.waitForFunction(() => document.querySelector('.native-page-host')?.getAttribute('aria-busy') === 'false');
  await page.evaluate(() => {
    window.__glassAudit = { header: document.querySelector('[data-site-header]'), origin: performance.timeOrigin };
    window.scrollTo(0, 0);
  });
  await page.waitForFunction(() => document.querySelector('.site-header-container').style.getPropertyValue('--header-blur') === '0.0px');
  const initial = await page.evaluate(() => {
    const header = document.querySelector('.site-header-container');
    return { position: getComputedStyle(header).position, top: header.getBoundingClientRect().top,
      contentTop: document.querySelector('.route-content').getBoundingClientRect().top,
      background: getComputedStyle(header).backgroundColor,
      innerBackground: getComputedStyle(header.querySelector('.tv-header__inner')).backgroundColor };
  });
  assert.equal(initial.position, 'fixed'); assert.equal(initial.top, 0); assert.equal(initial.contentTop, 0);
  assert.equal(initial.background, 'rgba(0, 0, 0, 0)');
  assert.equal(initial.innerBackground, 'rgba(0, 0, 0, 0)');
  await page.evaluate(() => window.scrollTo(0, 120));
  await page.waitForFunction(() => parseFloat(document.querySelector('.site-header-container').style.getPropertyValue('--header-blur')) > 5);
  const middle = await page.evaluate(() => parseFloat(document.querySelector('.site-header-container').style.getPropertyValue('--header-blur')));
  assert.ok(middle < 24);
  await page.evaluate(() => window.scrollTo(0, 700));
  await page.waitForFunction(() => {
    const nav = document.querySelector('[data-native-page]:not(.preparing)').shadowRoot.querySelector('.container-sticky-ICFJVRVE');
    return getComputedStyle(nav).opacity === '1'
      && document.querySelector('.site-header-container').style.getPropertyValue('--header-blur') === '24.0px';
  });
  const scrolled = await page.evaluate(() => {
    const header = document.querySelector('.site-header-container');
    const root = document.querySelector('[data-native-page]:not(.preparing)').shadowRoot;
    const nav = root.querySelector('.container-sticky-ICFJVRVE');
    const r = nav.getBoundingClientRect();
    return { blur: getComputedStyle(header, '::before').backdropFilter, mask: getComputedStyle(header, '::before').maskImage,
      top: r.top, bottom: r.bottom, headerBottom: header.getBoundingClientRect().bottom,
      radius: getComputedStyle(nav.querySelector('.navigation-ICFJVRVE')).borderRadius,
      overflow: getComputedStyle(root.querySelector('.page-body')).overflow };
  });
  assert.match(scrolled.blur, /blur\(24px\)/); assert.match(scrolled.mask, /linear-gradient/);
  assert.ok(scrolled.top >= scrolled.headerBottom && scrolled.bottom < 180);
  assert.ok(parseFloat(scrolled.radius) >= 24); assert.equal(scrolled.overflow, 'visible');

  // 点击向下与方向键向上均应定位到胶囊下方，且不会换文档或重建公共页头。
  await page.click('[data-section-tab="economy"]');
  const waitSection = id => page.waitForFunction(id => {
    const root = document.querySelector('[data-native-page]:not(.preparing)').shadowRoot;
    const section = root.querySelector(`[data-an-section-id="${id}"]`);
    const selected = root.querySelector(`[data-section-tab="${id}"]`);
    const offset = (parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--site-header-height')) || 64) + 93;
    return selected?.getAttribute('aria-selected') === 'true' && Math.abs(section.getBoundingClientRect().top - offset) < 3;
  }, id, { timeout: 12_000 });
  await waitSection('economy');
  await page.press('[data-section-tab="economy"]', 'Home');
  await waitSection('market-summary');
  const identity = await page.evaluate(() => ({ header: window.__glassAudit.header === document.querySelector('[data-site-header]'), origin: window.__glassAudit.origin === performance.timeOrigin }));
  assert.deepEqual(identity, { header: true, origin: true });
  console.log('沉浸导航通过：覆盖布局、实时背景模糊、渐隐遮罩、滚动强度、市场圆角胶囊、上下定位及键盘。');
}
