import { requestRaw } from '../../platform/http'

export interface StockMatch {symbol:string;code:string;name:string;sector?:string;industry?:string}

// 统一查询沪深北与港交所。单个市场超时仍保留其他市场的匹配项。
export function searchStocks(query:string, signal:AbortSignal) {
  return Promise.allSettled(['SSE','SZSE','BSE','HKEX'].map(async market => {
    const response = await requestRaw<{data:{items:StockMatch[]}}>({
      url:'/stocks', params:{market,search:query,page_size:6}, signal, timeout:8000,
    })
    return response.data.data?.items || []
  }))
}
