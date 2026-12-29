export type HeaderMenu = 'markets' | 'stocks' | 'news'
export interface HeaderEntry { id: string; title: string; href?: string; heading?: boolean }
export interface HeaderGroup extends HeaderEntry { icon: 'globe' | 'region' | 'news'; items: HeaderEntry[] }
// 目录是业务语义数据；Vue 负责当前分类、键盘焦点与显示状态。
export const headerGroups: Record<HeaderMenu,HeaderGroup[]> = {
 markets:[
  {id:'global-market',title:'全球市场',href:'/markets/',icon:'globe',items:[{id:'indices',title:'指数',href:'/markets/indices/'},{id:'world-economy',title:'世界经济',href:'/markets/world-economy/'},{id:'yield-curves',title:'收益率曲线',href:'/yield-curves/'}]},
  {id:'country-region',title:'国家/地区',href:'/markets/china/',icon:'region',items:[{id:'china-market',title:'中国',href:'/markets/china/'}]},
 ],
 stocks:[
  {id:'china-stocks',title:'中国股票',href:'/markets/stocks-china/',icon:'region',items:[{id:'overview',title:'概览',href:'/markets/stocks-china/'},{id:'sectors-industries',title:'板块和行业',href:'/markets/stocks-china/sectorandindustry-sector/'},{id:'china-stock-lists',title:'中国股票榜单',heading:true},{id:'all-stocks',title:'所有股票',href:'/markets/stocks-china/market-movers-all-stocks/'},{id:'large-cap',title:'大盘股',href:'/markets/stocks-china/market-movers-large-cap/'},{id:'gainers',title:'涨幅榜',href:'/markets/stocks-china/market-movers-gainers/'},{id:'losers',title:'跌幅榜',href:'/markets/stocks-china/market-movers-losers/'}]},
  {id:'world-stocks',title:'世界股票',href:'/screener/?market=all&sort=market_cap',icon:'globe',items:[{id:'world-stock-lists',title:'全球企业榜单',heading:true},{id:'largest-companies',title:'全球最大公司',href:'/screener/?market=all&sort=market_cap'},{id:'largest-non-us-companies',title:'最大的非美国公司',href:'/screener/?market=non-us&sort=market_cap'},{id:'largest-employers',title:'全球最大雇主',href:'/screener/?market=all&sort=employees'}]},
 ],
 news:[
  {id:'news-overview',title:'新闻',href:'/news/',icon:'news',items:[{id:'overview',title:'概览',href:'/news/'},{id:'corporate',title:'企业活动',href:'/news/corporate-activity/'},{id:'providers',title:'顶级供应商',heading:true},{id:'reuters',title:'Reuters',href:'/news/top-providers/reuters/'},{id:'business_wire',title:'BusinessWire',href:'/news/top-providers/business_wire/'},{id:'fx168',title:'FX168',href:'/news/top-providers/fx168/'},{id:'gelonghui',title:'Gelonghui',href:'/news/top-providers/gelonghui/'},{id:'globenewswire',title:'GlobeNewswire',href:'/news/top-providers/globenewswire/'},{id:'panews',title:'PANews',href:'/news/top-providers/panews/'}]},
  {id:'news-flow',title:'新闻流',href:'/news-flow/',icon:'news',items:[]},
 ],
}
export const headerStocks = [
 {symbol:'SSE:601398',name:'中国工商银行',logo:'/assets/39fe75f5900287ad-industrial-and-commercial-bank-of-china.svg'},
 {symbol:'SSE:600036',name:'招商银行',logo:'/assets/6292f46b19a72e45-china-merchants-bank.svg'},
 {symbol:'SSE:601166',name:'兴业银行股份有限公司',logo:'/assets/3bba1590ecf55ef4-industrial.svg'},
 {symbol:'SSE:601988',name:'中国银行',logo:'/assets/bc4b6a1ee128cc80-bank-of-china.svg'},
 {symbol:'SSE:601939',name:'中国建设银行',logo:'/assets/ab8dfabdcfe1abac-china-construction-bank.svg'},
 {symbol:'SSE:600941',name:'中国移动',logo:'/assets/f10799d69ea56df8-china-mobile.svg'},
]
export const headerSuggestions = [
 {code:'002594',name:'比亚迪',symbol:'SZSE:002594'}, {code:'300750',name:'宁德时代',symbol:'SZSE:300750'}, {code:'600028',name:'中国石化',symbol:'SSE:600028'}, {code:'600036',name:'招商银行',symbol:'SSE:600036'}, {code:'600276',name:'恒瑞医药',symbol:'SSE:600276'},
 {code:'000001',name:'上证综合指数',symbol:'SSE:000001'}, {code:'AAPL',name:'苹果公司',symbol:'NASDAQ:AAPL'}, {code:'NVDA',name:'英伟达',symbol:'NASDAQ:NVDA'}, {code:'TSLA',name:'特斯拉',symbol:'NASDAQ:TSLA'},
]
