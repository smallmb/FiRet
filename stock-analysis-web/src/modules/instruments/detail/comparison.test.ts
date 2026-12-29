import { describe, expect, it, vi } from 'vitest'
import { compareCloses, stockPeers } from './comparison'
import { requestRaw } from '../../../platform/http'
import { seasonalYears } from './seasonal-model'

// 模拟新旧接口混用时的缺图记录，避免按代码重新拼接不存在的图片。
vi.mock('../../../platform/http', () => ({ requestRaw: vi.fn() }))
it('同行只使用已返回的图标地址，保留没有图标的证券', async () => {
  const items = [
    {symbol:'SSE:603993'},
    {symbol:'SZSE:000901',logo_url:null},
    {symbol:'SZSE:001283'},
    {symbol:'SZSE:001382',logo_url:'/api/v1/market/logos/CN/SZSE/001382'},
  ]
  vi.mocked(requestRaw).mockResolvedValueOnce({data:{data:{items}}} as Awaited<ReturnType<typeof requestRaw>>)
  const peers = await stockPeers('SSE:603993','配送服务','批发分销商',new AbortController().signal)
  expect(peers).toEqual(items.slice(1))
})

const bar=(time:string,close:number)=>({time,open:100,high:110,low:80,close,volume:100})
// 不同市场有不同的休市日，不能按数组下标直接对齐。
describe('详情页的时间口径',()=>{
  it('只用共同交易日，两个序列共享起点',()=>{
    const first=[bar('2025-01-02',10),bar('2025-01-03',11),bar('2025-01-06',15)]
    const second=[bar('2025-01-02',40),bar('2025-01-06',30)]
    const rows=compareCloses(first,second,20)
    expect(rows).toHaveLength(2)
    expect(rows[0]).toMatchObject({left:0,right:0})
    expect(rows[1]).toMatchObject({left:50,right:-25})
  })
  it('不足两个有效共同日期时不绘制收益曲线',()=>{
    const rows=[bar('2025-01-02',0),bar('2025-01-03',10)]
    expect(compareCloses(rows,rows,60)).toEqual([])
  })
  it('月度独立计算，年内累计采用连乘，排除不完整年度',()=>{
    const rows=Array.from({length:12},(_,i)=>bar('2025-'+String(i+1).padStart(2,'0')+'-01',110))
    expect(seasonalYears(rows,2025)).toEqual([])
    expect(seasonalYears(rows.slice(1),2026)).toEqual([])
    const year=seasonalYears(rows,2026)[0]!
    expect(year.values[1]?.monthly).toBeCloseTo(10)
    expect(year.values[1]?.cumulative).toBeCloseTo(21)
  })
})
