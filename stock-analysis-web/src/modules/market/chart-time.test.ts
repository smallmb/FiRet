import { expect,it } from 'vitest'
import { buildTradingSessionWhitespace,mergeChartTimeline,toChartTime } from './chart-time'

it('日内时间轴保留交易时段留白与真实价格，午休不补价格',()=>{
  const time=Date.parse('2026-12-03T09:30:00+08:00')/1000
  expect(toChartTime(time*1000)).toBe(time)
  const rows=[{time,value:40}]
  const whitespace=buildTradingSessionWhitespace(rows,[],'2026-12-03','CN')
  const timeline=mergeChartTimeline(rows,whitespace)
  expect(timeline.find(row=>row.time===time)).toEqual({time,value:40})
  expect(timeline.some(row=>row.time===Date.parse('2026-12-03T12:00:00+08:00')/1000)).toBe(false)
  expect(timeline.at(-1)?.time).toBe(Date.parse('2026-12-03T15:00:00+08:00')/1000)
})

// 早盘只有一个真实价格时，两个市场均应保留整个交易日的可见范围。
it.each([['CN','15:00',242],['HK','16:00',332]] as const)('首条报价保留 %s 全天刻度', (market,end,count)=>{
  const epoch=(clock:string)=>Date.parse(`2026-12-14T${clock}:00+08:00`)/1000
  const rows=[{time:epoch('09:31'),value:42}]
  const timeline=mergeChartTimeline(rows,buildTradingSessionWhitespace(rows,[],'2026-12-14',market))
  expect(timeline).toHaveLength(count)
  expect(timeline[0]).toEqual({time:epoch('09:30')})
  expect(timeline.at(-1)).toEqual({time:epoch(end)})
  expect(timeline.filter(point=>'value' in point)).toEqual(rows)
  expect(timeline.some(point=>point.time===epoch('12:30'))).toBe(false)
})
