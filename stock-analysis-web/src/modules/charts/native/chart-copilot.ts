// 图表助手传递标的和显示周期，行情由后端查询。
export interface ChartCopilotContext {
  symbol: string
  name: string
  timeframe: string
  currency: string
  sma20: boolean
}
