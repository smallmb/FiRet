import { expect, it } from 'vitest'
import { dailyBars, distinctNews, newsMarkers, rangeStart } from './market-chart-data'

// 检查新闻不会前移到上一交易日，多篇同日新闻只绘制一个标记。
it('按交易日对齐已收录的新闻和日线', () => {
  const base = { time:'2026-12-10', open:10, high:13, low:9, close:11, volume:30 }
  const bars = dailyBars([base,{...base, time:'2026-12-09'}, {...base,close:12}, {...base,open:null}])
  expect(bars.map(bar => bar.close)).toEqual([11,12])
  const dates = ['2024-02-28','2024-02-29','2024-03-31'].map(time=>({...base,time}))
  expect(rangeStart(dates,1)).toBe(1)
  const news = ['2026-12-11','2026-12-10','2026-12-10',null].map((published_at, i) =>
    ({ id:String(i), published_at, title:'新闻', publisher:'', url:null, summary:'', symbols:[] }))
  const story = { ...news[1], publisher:'来源甲' }
  expect(distinctNews([story,{...story, id:'转载'},{...story,publisher:'来源乙'}])).toHaveLength(2)
  expect(newsMarkers(bars, news)).toEqual([['2026-12-10',2]])
})
