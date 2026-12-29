import { expect, it } from 'vitest'
import { starterPrompts } from './copilot-suggestions'

it('按页面上下文提供默认问题', () => {
  expect(starterPrompts({ path: '/symbols/SZSE-000338/' }).join()).toContain('这只股票')
  const prompts = starterPrompts({ path: '/symbols/SZSE-000338/', instrumentName: '潍柴动力', instrumentKind: 'stock' })
  expect(prompts.every(prompt => prompt.includes('潍柴动力'))).toBe(true)
  expect(starterPrompts({ path: '/symbols/SSE-000001/', instrumentName: '上证综合指数', instrumentKind: 'index' })
    .join()).not.toContain('财报')
  expect(starterPrompts({ path: '/news/' }).join()).toContain('新闻')
  expect(starterPrompts({ path: '/markets/china/' }).join()).toContain('市场表现')
})

