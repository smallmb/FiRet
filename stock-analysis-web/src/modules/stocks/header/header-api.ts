import type { StockDetail } from '../types'
import { requestRaw } from '../../../platform/http'

export interface StockHeaderPayload {
  data: { profile: StockDetail['profile']; quote: StockDetail['quote'] & { market_status?: 'open'|'break'|'closed'; display_mode?: string; next_open_at?: string; delay_seconds?: number } }
  as_of?: string | null
  delay_minutes?: number
}
export interface ListingProduct { code: string; exchange: string; currency: string; isin?: string; isPrimary?: boolean }
// 页头只读取当前证券身份和报价，不额外加载下方财务、新闻或图表。
export async function getStockHeader(symbol:string,signal:AbortSignal) {
  return (await requestRaw<StockHeaderPayload>({url:`/stocks/${encodeURIComponent(symbol)}`,signal,timeout:12000})).data
}
export async function getListingProducts(symbol:string,signal:AbortSignal) {
  // 仅展示当前证券经数据库核验的上市身份。
  const [market,code]=symbol.split(':') as [string,string]
  const {data}=await requestRaw<{listing:{isin?:string}|null}>({url:'/stocks/'+encodeURIComponent(symbol)+'/listing',signal})
  const current:ListingProduct={code,exchange:market,currency:market==='HKEX'?'HKD':'CNY',isin:data.listing?.isin,isPrimary:true}
  return [current]
}
