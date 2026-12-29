import { requestRaw } from '../../platform/http'
import type { StockBarsResult } from '../stocks/types'
export interface InstrumentCatalogItem {name:string;ticker:string;exchange:string;exchange_name:string;currency:string;currency_name:string;kind:string;country:string;sector?:string;industry?:string;related?:string[]}
export interface InstrumentBarPayload {data:StockBarsResult;data_mode?:string;provider?:string;as_of?:string;warning?:string}
// 指数沿用原有行情接口与发布口径；不把页面快照替换成实时指数报价。
export async function getInstrumentBars(symbol:string,period:string,signal:AbortSignal,fullDay=false):Promise<InstrumentBarPayload>{return(await requestRaw<InstrumentBarPayload>({url:`/market/indices/${encodeURIComponent(symbol)}/bars`,params:{period,full_day:fullDay},signal,timeout:15000})).data}
export async function getInstrumentCatalog(signal:AbortSignal){return(await requestRaw<{symbols:Record<string,InstrumentCatalogItem>}>({baseURL:'/',url:'/static/data/symbol-detail-catalog.json',signal})).data.symbols}
export async function getSavedInstrumentQuote(symbol:string,signal:AbortSignal){const response=await requestRaw<{asOf:string;quotes:Record<string,{price:number;changeAbs:number;changePercent:number;open?:number;high?:number;low?:number;volume?:number}>}>({baseURL:'/',url:'/static/data/stock-market-snapshot.json',signal});return{asOf:response.data.asOf,quote:response.data.quotes[symbol]}}
