// 页头只支持本次迁移的公司证券，指数继续使用原有独立页面。
export function stockHeaderIdentity(path:string,query:Record<string,unknown>={}) {
  if(query.view==='index'||query.macro_symbol)return
  const match=path.replace(/\/index\.html$/,'/').match(/^\/symbols\/((?:SSE|SZSE|BSE)-\d{6}|HKEX-\d{1,5})(?:\/(financials-overview|documents|news|technicals|forecast-price-target|seasonals))?\/?$/i)
  if(!match)return
  const slug=String(query.stock_symbol||match[1]).toUpperCase()
  if(!/^(?:SSE-6\d{5}|SZSE-[03]\d{5}|BSE-\d{6}|HKEX-\d{1,5})$/.test(slug)||slug.startsWith('SZSE-399'))return
  const normalized=slug.replace(/^HKEX-(\d+)$/,(_,code:string)=>`HKEX-${code.padStart(5,'0')}`)
  return {slug:normalized,symbol:normalized.replace('-',':'),tab:match[2]||''}
}
export const stockHeaderTabs=[['','概览'],['financials-overview','财务'],['documents','申报文件'],['news','新闻'],['technicals','技术指标'],['forecast-price-target','预测'],['seasonals','季节性']] as const
export function classificationLink(field:'sector'|'industry',sector:string|null,industry:string|null,market:string){
  if(!sector||field==='industry'&&!industry)return
  const query=new URLSearchParams({market:market==='HKEX'?'HKEX':'CN',[field+'_id']:field==='industry'?`${sector}::${industry}`:sector})
  return `/stocks/${field==='sector'?'sectors':'industries'}?${query}`
}
export function headerTime(value:string|null|undefined){if(!value||!Number.isFinite(Date.parse(value)))return '';return '在GMT+8 '+new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Shanghai',hour:'2-digit',minute:'2-digit',hour12:false}).format(new Date(value))}
