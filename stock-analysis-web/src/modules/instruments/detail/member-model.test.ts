import { expect, it } from 'vitest'
import { sortedMembers } from './member-model'

// 零涨跌是有效行情，排序和筛选不能丢弃无行情的公司。
it('成分股升降序均将缺失值置后，原始顺序不变',()=>{
  const rows=[
    {symbol:'SSE:600001',name:'甲',change_percent:null},
    {symbol:'SSE:600002',name:'乙',change_percent:0},
    {symbol:'SSE:600003',name:'丙',change_percent:-1}
  ]
  const names=(desc:boolean)=>sortedMembers(rows,'sse','change_percent',desc).map(r=>r.name)
  expect(names(true)).toEqual(['乙','丙','甲'])
  expect(names(false)).toEqual(['丙','乙','甲'])
  expect(sortedMembers(rows,' 甲 ','symbol',false)).toEqual([rows[0]])
  expect(rows[0]?.name).toBe('甲')
})
