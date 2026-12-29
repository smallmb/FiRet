import { test as base } from '@playwright/test'

export { expect } from '@playwright/test'

// 页面回归使用本地样本，避免本机后端的运行状态改变错误注入与权限断言。
export const test = base.extend({
  page: async ({ page }, use) => {
    await page.route('**/api/v1/news', route => route.abort())
    await use(page)
  },
})
