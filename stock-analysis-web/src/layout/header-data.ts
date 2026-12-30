export type HeaderMenu = 'markets' | 'stocks' | 'news'
// 搜索框的默认证券建议（覆盖中国大陆与香港代表标的）。
export const headerSuggestions = [
  { code: '002594', name: '比亚迪', symbol: 'SZSE:002594' },
  { code: '300750', name: '宁德时代', symbol: 'SZSE:300750' },
  { code: '600036', name: '招商银行', symbol: 'SSE:600036' },
  { code: '600276', name: '恒瑞医药', symbol: 'SSE:600276' },
  { code: '00700', name: '腾讯控股', symbol: 'HKEX:00700' },
  { code: '09988', name: '阿里巴巴-W', symbol: 'HKEX:09988' },
  { code: '000001', name: '上证综合指数', symbol: 'SSE:000001' },
  { code: 'HSI', name: '恒生指数', symbol: 'HKEX:HSI' },
]
