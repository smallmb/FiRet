import assert from 'node:assert/strict';

// 使用真实页面交互检查原生业务组件，覆盖数据身份、历史、主题与失败恢复。
export async function checkNativeBusiness(page, base = 'http://127.0.0.1:5174') {
  const stockReady = () => page.waitForFunction(() => document.querySelector('[data-vue-page="stock"]')?.getAttribute('aria-busy') === 'false' && document.querySelector('h1')?.textContent !== '600036');
  const newsReady = () => page.waitForFunction(() => document.querySelector('[data-vue-page="news-flow"]')?.getAttribute('aria-busy') === 'false');
  await page.goto(base + '/#/news-flow/'); await page.reload(); await newsReady();
  await page.cdp('Runtime.enable'); await page.events();
  await page.evaluate(() => { window.__businessAudit = { header: document.querySelector('[data-site-header]'), origin: performance.timeOrigin }; });
  assert.equal(await page.evaluate(() => Boolean(document.querySelector('[data-native-page]'))), false);
  const first = await page.evaluate(() => { const row = document.querySelector('.nf-news-row'); return { id:row.dataset.newsId, title:row.querySelector('.nf-headline').textContent, provider:row.querySelector('.nf-provider').textContent }; });
  await page.click('.nf-news-row >> nth=0'); await page.waitForSelector('.nf-reader h2');
  assert.equal(await page.evaluate(() => document.querySelector('.nf-reader h2').textContent), first.title);
  await page.click('[data-action="add-filter"]'); await page.click('[data-value="source"]');
  await page.click(`[data-value=${JSON.stringify(first.provider)}]`); await page.press('#nf-filter-popover input', 'Escape');
  await page.waitForFunction(() => location.hash.includes('source='));
  assert.ok(await page.evaluate(provider => [...document.querySelectorAll('.nf-news-row .nf-provider')].every(n => n.textContent === provider), first.provider));
  assert.equal(await page.evaluate(() => document.querySelector('.nf-reader h2').textContent), first.title);
  await page.click('[data-action="toggle-filters"]'); assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector('#nf-filters')).display), 'none');
  await page.click('[data-action="toggle-filters"]');
  const scrollable = await page.evaluate(() => { const reader = document.querySelector('.nf-reader'); reader.scrollTop = 300; return reader.scrollHeight > reader.clientHeight + 240; });
  if (scrollable) {
    await page.waitForFunction(() => document.querySelector('.site-header-container').style.getPropertyValue('--header-blur') === '24.0px');
    const positions = await page.evaluate(() => ({reader:document.querySelector('.nf-reader').getBoundingClientRect().top, toolbar:document.querySelector('.nf-reader-toolbar').getBoundingClientRect().top, header:document.querySelector('.site-header-container').getBoundingClientRect().bottom}));
    assert.equal(positions.reader, 0); assert.ok(Math.abs(positions.toolbar-positions.header)<2);
  }
  await page.click('[data-action="close-reader"]'); await page.waitForFunction(() => !document.querySelector('.nf-reader'));
  console.log('新闻流：原生渲染、文章 URL、来源筛选、过滤器折叠、阅读滚动和关闭通过。');

  await page.goto(base + '/#/symbols/SSE-600036/'); await stockReady();
  assert.equal(await page.evaluate(() => document.querySelector('h1').textContent), '招商银行');
  await page.evaluate(() => { window.__businessAudit.stockHeader = document.querySelector('[data-stock-header]'); });
  for (const [label, selector] of [['财务','.stock-financials'],['申报文件','.stock-tab-content h2'],['新闻','.stock-news'],['技术指标','.stock-technicals'],['预测','.stock-forecast'],['季节性','.stock-seasonals'],['概览','.stock-price-chart']]) {
    const index = await page.evaluate(label => [...document.querySelectorAll('#symbol-page-tabs a')].findIndex(n => n.textContent === label), label);
    await page.click(`#symbol-page-tabs a >> nth=${index}`); await page.waitForSelector(selector);
    const state = await page.evaluate(() => ({native:!document.querySelector('[data-native-page]'),header:window.__businessAudit.stockHeader===document.querySelector('[data-stock-header]'),shell:window.__businessAudit.header===document.querySelector('[data-site-header]'),document:window.__businessAudit.origin===performance.timeOrigin}));
    assert.deepEqual(state,{native:true,header:true,shell:true,document:true},label);
  }
  await page.click('#symbol-page-tabs a >> nth=1'); await page.waitForSelector('.stock-financials');
  await page.click('.financial-views button >> nth=1'); await page.waitForSelector('.financial-table-scroll tbody tr');
  assert.ok(await page.evaluate(() => document.querySelectorAll('.financial-table-scroll tbody tr').length > 0));
  await page.click('#symbol-page-tabs a >> nth=4'); await page.waitForFunction(() => document.querySelector('.stock-technicals')?.getAttribute('aria-busy') === 'false');
  assert.equal(await page.evaluate(() => document.querySelectorAll('.technical-gauges section').length),3);
  await page.click('.technical-intervals [data-interval="1W"]'); await page.waitForFunction(() => document.querySelector('.stock-technicals')?.getAttribute('aria-busy') === 'false');
  assert.equal(await page.evaluate(() => document.querySelectorAll('.technical-intervals [aria-selected="true"]')[0].textContent),'1 周');
  console.log('股票页：证券身份正确、七个页签保持头部与文档、财务报表及评级周期切换通过。');

  for (const mode of ['light','dark']) {
    if (await page.evaluate(() => document.documentElement.dataset.theme) !== mode) { await page.click('.js-header-user-menu-button >> nth=0'); await page.click('.replica-account-theme'); }
    await page.waitForFunction(mode => document.documentElement.dataset.theme === mode,mode);
    for (const path of ['/symbols/SSE-600036/financials-overview/','/news-flow/']) {
      await page.goto(base + '/#' + path); if(path.includes('/symbols/')) await stockReady(); else await newsReady();
      const colors = await page.evaluate(() => ({body:getComputedStyle(document.body).backgroundColor,view:getComputedStyle(document.querySelector('[data-vue-page="stock"],.native-news-flow')).backgroundColor}));
      assert.equal(colors.body,mode==='dark'?'rgb(0, 0, 0)':'rgb(255, 255, 255)');assert.equal(colors.view,colors.body);
    }
  }
  for (const width of [1440,390]) {
    await page.cdp('Emulation.setDeviceMetricsOverride',{width,height:844,deviceScaleFactor:1,mobile:false});
    for (const path of ['/symbols/SSE-600036/financials-overview/','/symbols/SZSE-300750/technicals/','/news-flow/']) {
      await page.goto(base + '/#' + path); if(path.includes('/symbols/')) await stockReady(); else await newsReady();
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth>innerWidth+1),false,path);
    }
  }
  await page.cdp('Emulation.clearDeviceMetricsOverride');
  await page.goto(base + '/#/symbols/SSE-600036/'); await page.goto(base + '/#/symbols/SZSE-300750/'); await page.goto(base + '/#/symbols/SSE-600028/');
  await page.waitForFunction(() => document.querySelector('h1')?.textContent==='中国石化' && document.querySelector('[data-vue-page="stock"]')?.getAttribute('aria-busy')==='false');
  await page.cdp('Network.enable'); await page.cdp('Network.setBlockedURLs',{urls:['*stocks/SSE%3A600036*']});
  await page.goto(base + '/#/symbols/SSE-600036/'); await page.waitForSelector('.stock-page-state[role="alert"]');
  await page.cdp('Network.setBlockedURLs',{urls:[]}); await page.click('.stock-page-state button'); await stockReady();
  assert.equal(await page.evaluate(() => document.querySelector('h1').textContent),'招商银行');
  const exceptions=(await page.events()).filter(e=>e.method==='Runtime.exceptionThrown').map(e=>e.params.exceptionDetails.exception?.description||e.params.exceptionDetails.text);
  assert.deepEqual(exceptions,[]);
  console.log('跨页主题、1440/390 像素边界、快速切证券、失败恢复和无未处理异常通过。');
}
