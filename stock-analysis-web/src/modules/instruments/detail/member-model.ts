// 名单、行情与估值可能来自不同日期，日期和币种跟随各自字段。
export const columns = [
  ['symbol','商品代码'],['market_cap','总市值'],['price','价格'],['change_percent','涨跌 %'],
  ['volume','成交量'],['pe_ttm','P/E'],['dividend_yield_percent','股息收益率'],
  ['as_of','行情日期'],['valuation_date','估值日期']
] as const
export type Key = typeof columns[number][0]
export type Member = {
  symbol:string
  name:string|null
  logo_url?:string|null
  as_of?:string|null
  valuation_date?:string|null
  valuation_currency?:string
  currency?:string
  provider?:string
  valuation_source?:string
} & Partial<Record<Exclude<Key,'symbol'|'as_of'|'valuation_date'>,number|null>>

// 先筛选与排序再分页。两个方向都将缺失值放在最后，保留无报价的真实成分。
export function sortedMembers(rows:Member[],input:string,key:Key,descending:boolean){
  const needle=input.trim().toUpperCase()
  return rows.filter(row=>(row.symbol+' '+(row.name||'')).toUpperCase().includes(needle)).sort((a,b)=>{
    const left=a[key],right=b[key]
    if(left==null||right==null)return Number(left==null)-Number(right==null)
    return (left<right?-1:left>right?1:0)*(descending?-1:1)
  })
}
