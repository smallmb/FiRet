import type { StockBar } from '../../stocks/types'
import { toChartTime } from '../../market/chart-time'

// 复用按交易时间排序的日线。只纳入覆盖十二个月且已结束的自然年。
export function seasonalYears(rows:StockBar[],currentYear:number) {
  const years=new Map<number,Map<number,{open:number;close:number}>>()
  for(const row of rows){
    const time=toChartTime(row.time)
    const date=new Date(typeof time==='number'?(time+8*3600)*1000:time)
    const year=date.getUTCFullYear()
    if(!Number.isFinite(year)||year>=currentYear||!Number.isFinite(row.close))continue
    const month=date.getUTCMonth()
    if(!years.has(year))years.set(year,new Map())
    const months=years.get(year)!
    const first=months.get(month)
    if(first)first.close=row.close
    else months.set(month,{open:row.open??NaN,close:row.close})
  }
  return [...years.entries()].sort(([a],[b])=>b-a).flatMap(([year,months])=>{
    if(months.size!==12||[...months.values()].some(item=>!(item.open>0&&item.close>0)))return []
    let total=1
    const values=Array.from({length:12},(_,i)=>{
      const item=months.get(i)!
      const ratio=item.close/item.open
      total*=ratio
      return {monthly:(ratio-1)*100,cumulative:(total-1)*100}
    })
    return [{year,values}]
  })
}
