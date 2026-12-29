import { expect, it } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { routes } from '../router/routes'
import paths from './native-routes.json'

// 保证历史地址均有业务组件，避免旧模板删除后落入错误页。
const router = createRouter({ history: createMemoryHistory(), routes })
it.each(paths)('兼容地址 %s 应进入 Vue 页面', path => {
  const record = router.resolve(path).matched.at(-1)
  expect(record?.path).not.toContain('pathMatch')
  expect(record?.components?.default || record?.redirect).toBeTruthy()
})
