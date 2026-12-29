import { requestRaw } from '../../../platform/http'
import type { RegionQuote } from '../../market/region/api'
import type { StockBar } from '../../stocks/types'
import { getPageBars } from '../../stocks/stock-page-api'
import { getInstrumentBars } from '../instrument-api'
import { toChartTime } from '../../market/chart-time'

// 大陆与香港分开筛选，报价按接口返回的日期展示。
export async function stockPeers(symbol:string,sector:string|null,industry:string|null,signal:AbortSignal){
  const market=symbol.startsWith('HKEX:')?'HKEX':'CN'
  const {data}=await requestRaw<{data:{items:RegionQuote[]}}>({
    url:'/stocks',params:{market,sector,industry,page_size:24},signal
  })
  // 缺图证券沿用头像组件的首字回退，只加载接口确认存在的文件。
  return data.data.items.filter(row=>row.symbol!==symbol)
}

export async function peerHistory(symbol:string,index:boolean,signal:AbortSignal){
  const payload=index?await getInstrumentBars(symbol,'全部',signal):await getPageBars(symbol,'1D','none',signal)
  return payload.data.bars
}

// 只在双方都有收盘价的交易日计算相对表现，不补齐停牌日，不混用复权口径。
function dailyCloses(rows:StockBar[]){
  const result=new Map<number,number>()
  for(const row of rows){
    const value=toChartTime(row.time)
    const time=typeof value==='number'?value:Date.parse(value)/1000
    if(Number.isFinite(time)&&Number.isFinite(row.close)&&row.close>0)result.set(time,row.close)
  }
  return result
}
export function compareCloses(primary:StockBar[],other:StockBar[],limit:number){
  const a=dailyCloses(primary),b=dailyCloses(other)
  const times=[...a.keys()].filter(time=>b.has(time)).sort((x,y)=>x-y).slice(-limit)
  if(times.length<2)return []
  const first=times[0]!
  return times.map(time=>({time,left:(a.get(time)!/a.get(first)!-1)*100,right:(b.get(time)!/b.get(first)!-1)*100}))
}
