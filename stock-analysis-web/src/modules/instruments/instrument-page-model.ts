import type {InstrumentSection} from './instrument-types'

// 默认版位只定义本品种的业务结构，不复制另一个证券的标识符、价格或持仓。
export function instrumentSection(id:string,title:string,kind:string):InstrumentSection {
  return {id,title,kind,metrics:[],paragraphs:[],cards:[],links:[],tables:[],subheadings:[]}
}
export function detailSections(original:InstrumentSection[]|undefined,index:boolean,name:string,identity:{ticker:string;exchange:string;country:string},kind:string):InstrumentSection[] {
  const sections=(original||[]).map(section=>({...section,cards:[...section.cards],metrics:[...section.metrics]}))
  const ensure=(id:string,title:string,type:string)=>{if(!sections.some(section=>section.kind===type))sections.push(instrumentSection(id,title,type))}
  if(index){
    ensure('index-breadth',`${name}市场广度`,'breadth')
    ensure('index-info','指数信息','info')
    ensure('index-news','新闻','news')
    ensure('index-technicals','技术指标','technical')
    ensure('index-seasonals','季节性','seasonal')
    ensure('index-funds',`追踪${name}的基金`,'funds')
    const info=sections.find(section=>section.kind==='info')!
    if(!info.metrics.length)info.metrics=[{label:'代码',value:identity.ticker},{label:'交易所',value:identity.exchange},{label:'国家 / 地区',value:identity.country}]
    return sections.map(section=>section.kind==='breadth'?{...section,title:`${name}市场广度`}:section)
  }
  if(!sections.length){
    const info=instrumentSection('instrument-info',kind==='stock'?'公司信息':kind==='etf'?'基金信息':kind==='bond'?'债券信息':'商品信息','info')
    info.metrics=[{label:'代码',value:identity.ticker},{label:'交易所',value:identity.exchange}]
    sections.push(info)
    ensure('instrument-news','新闻','news')
    ensure('instrument-technicals','技术指标','technical')
    ensure('instrument-seasonals','季节性','seasonal')
    if(kind==='etf')ensure('fund-holdings','基金持仓','holdings')
    if(kind==='stock')ensure('instrument-financials','财务指标','financial')
    if(kind==='future')ensure('instrument-contracts','最近合约','contracts')
  }
  return sections
}
