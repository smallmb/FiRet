import { describe, expect, it } from 'vitest'
import { detailIdentity } from './identity'
import { orderedBars, sessionPoints } from './useHistory'

// 旧指数链接允许借用上证路径，股票与指数同号时不能混用交易所。
describe('证券详情路由', () => {
  it('采样报价只保留同日有效时点，不能替代已有分钟线', () => {
    const data = {
      symbol:'SSE:600036', interval:'1m', session_date:'2026-12-11', bars:[],
      quote_points:[
        {time:'2026-12-11T14:32:00+08:00',value:12},
        {time:'2026-12-10T14:31:00+08:00',value:10},
        {time:'2026-12-11T14:31:00+08:00',value:11},
        {time:'2026-12-11T14:33:00+08:00',value:0}
      ]
    }
    expect(sessionPoints(data).map(row=>row.close)).toEqual([11,12])
    expect(sessionPoints({...data,quote_points:data.quote_points.slice(0,1)})).toEqual([{time:data.quote_points[0]!.time,close:12}])
    const bars=[{time:'2026-12-11T14:31:00+08:00',open:10,close:11,high:12,low:9,volume:100}]
    expect(sessionPoints({...data,bars})).toEqual(bars)
  })
  it('识别上证、深证和港股指数', () => {
    expect(detailIdentity('SSE-000001',{})).toEqual({kind:'index',symbol:'SSE:000001'})
    expect(detailIdentity('SZSE-399001',{}).kind).toBe('index')
    expect(detailIdentity('HKEX-HSI',{}).kind).toBe('index')
    expect(detailIdentity('SSE-000001',{view:'index',index_symbol:'CSI:000300'}).symbol).toBe('CSI:000300')
  })
  it('区分同号股票并补齐香港股票代码', () => {
    expect(detailIdentity('SZSE-000001',{})).toEqual({kind:'stock',symbol:'SZSE:000001'})
    expect(detailIdentity('SSE-600036',{}).kind).toBe('stock')
    expect(detailIdentity('BSE-920001',{}).kind).toBe('stock')
    expect(detailIdentity('HKEX-700',{}).symbol).toBe('HKEX:00700')
  })
  it('不将外汇和期货识别为股票或指数', () => {
    expect(detailIdentity('EURUSD',{}).kind).toBe('other')
    expect(detailIdentity('COMEX-GC1!',{}).kind).toBe('other')
  })
  it('同一时间保留最后有效报价，按交易时间绘制', () => {
    const point = {open:10,high:12,low:9,close:10,volume:12,time:'2026-12-11'}
    const bars = orderedBars([point,{...point,time:'2026-12-10'},{...point,close:11},{...point,close:NaN}])
    expect(bars.map(row=>row.close)).toEqual([10,11])
  })
})
