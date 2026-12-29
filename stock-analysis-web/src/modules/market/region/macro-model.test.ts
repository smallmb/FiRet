import { expect, it } from 'vitest'
import { historyPoints, recentReleases, indicatorPath } from './macro-model'

// 乱序、重复、非法日期和有效零值都可能出现在历史序列中。
const row = {
  name: '测试', code: 'lpr1', unit: '%', frequency: 'release',
  points: ['2024-02-29','2023-02-27','2023-02-28','2023-02-28','2023-02-29']
    .map((day, value) => ({ value, period_end: day, period_label: day })),
}
it('按报告日截取整年并保留闰日对应的上年末日', () => {
  expect(historyPoints(row, 1).map(p => p.value)).toEqual([3,0])
  expect(historyPoints(row).map(p => p.value)).toEqual([1,3,0])
})
it('日历仅使用公布日期并保留同指标的前值', () => {
  const events = recentReleases([row,{ ...row, frequency:'quarter' }])
  expect(events).toHaveLength(3)
  expect(events[0].previous?.value).toBe(3)
  expect(events[2].previous).toBeUndefined()
  expect(indicatorPath(row.code)).toBe('/symbols/ECONOMICS-CNINTR/')
  expect(indicatorPath('central_debt_gdp')).toContain('category=gov')
})
