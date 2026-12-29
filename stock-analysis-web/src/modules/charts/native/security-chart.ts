import { getPageBars, getPageQuote, type Fundamentals } from '../../stocks/stock-page-api'
import { getInstrumentBars } from '../../instruments/instrument-api'
import { detailIdentity } from '../../instruments/detail/identity'
import { getRegionalIndices } from '../../market/index-quote-api'
import { requestRaw } from '../../../platform/http'
import type { ChartSnapshot } from './chart-model'

// 两个图表入口共用详情页的证券身份与日线接口，只显示可核实的收盘数据。
export async function securityChart(raw:string, signal:AbortSignal): Promise<ChartSnapshot> {
  const identity = detailIdentity(raw,{})
  if(identity.kind==='other') throw new Error('不支持的证券')
  const {symbol,kind} = identity
  const [exchange,ticker] = symbol.split(':') as [string,string]
  const index = kind==='index'
  const history = index ? getInstrumentBars(symbol,'全部',signal) : getPageBars(symbol,'1D','none',signal)
  const info = index ? getRegionalIndices(exchange==='HKEX'?'HKEX':'CN',signal)
    .then(r=>({name:r.data.indices.find(row=>row.symbol===symbol)?.name||ticker,sector:'指数',industry:exchange}))
    : getPageQuote(symbol,signal).then(r=>r.data.profile)
  const facts = index ? undefined : requestRaw<Fundamentals>({url:'/stocks/'+encodeURIComponent(symbol)+'/fundamentals',signal})
    .then(r=>r.data.valuation).catch(()=>undefined)
  const [{data},profile,valuation] = await Promise.all([history,info,facts])
  const bars = data.bars.flatMap(row => {
    if(row.open==null || ![row.open,row.high,row.low,row.close,row.volume].every(Number.isFinite))return []
    return [{date:String(row.time).slice(0,10),open:row.open,high:row.high,low:row.low,close:row.close,volume:row.volume}]
  }).sort((a,b)=>a.date.localeCompare(b.date))
  const last=bars.at(-1), previous=bars.at(-2)
  if(!last || !previous?.close) throw new Error('缺少可核验的日线')
  return {
    ticker,exchange,name:profile.name,currency:index?'点':exchange==='HKEX'?'HKD':'CNY',bars,
    quote:{last:last.close,change_percent:(last.close/previous.close-1)*100,volume:last.volume},
    fundamentals:{sector:profile.sector,industry:profile.industry,market_cap_basic:valuation?.market_cap??null,
      price_earnings_ttm:valuation?.pe_ttm??null,dividends_yield:valuation?.dividend_yield_percent??null}
  }
}
