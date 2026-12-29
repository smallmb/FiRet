import { requestRaw } from '../../platform/http'
import catalog from './economy-catalog.json'
import references from './economy-reference.json'

export interface MacroPoint { value: number; period_end: string; period_label: string; published_at?: string }
export interface MacroMetric { code: string; name: string; unit: string; frequency?: string; points: MacroPoint[]; latest?: MacroPoint | null; previous?: MacroPoint | null; next_release?: string | null; forecast?: number | null; source_api?: string }
export const categories: Record<string, { label: string; items: { code: string; name: string }[] }> = catalog
export const referencePages: Record<string, { title: string; sections: string[]; links: {code:string;name:string}[]; faqs:{question:string;answer:string}[] }> = references
export { localCodes } from './indicator-codes'
export const formatValue = (value: unknown) => value == null || value === '' || !Number.isFinite(Number(value)) ? '—' : Number(value).toLocaleString('zh-CN',{maximumFractionDigits:3})
export function normalizeMetric(metric: MacroMetric): MacroMetric {
  const points = (metric.points || []).filter(point => point.value != null && Number.isFinite(Number(point.value))).map(point => ({...point,value:Number(point.value)})).sort((a,b) => a.period_end.localeCompare(b.period_end))
  return {...metric,points,latest:metric.latest || points.at(-1) || null,previous:metric.previous || points.at(-2) || null}
}
export async function getMacroMetrics(signal: AbortSignal): Promise<MacroMetric[]> {
  const response = await requestRaw<{data:MacroMetric[]}>({url:'/market/macro',signal})
  return Array.isArray(response.data.data) ? response.data.data.map(normalizeMetric) : []
}
export async function getCountryMetrics(category: string, signal: AbortSignal): Promise<{items:MacroMetric[];summary:MacroMetric[]}> {
  try {
    const response = await requestRaw<{data:{items:MacroMetric[];summary:(MacroMetric & {key?:string})[]}}>({url:'/market/macro/country',params:{category},signal})
    return {items:(response.data.data.items || []).map(normalizeMetric),summary:(response.data.data.summary || []).map(row => normalizeMetric({...row,code:row.code || row.key || ''}))}
  } catch (error) {
    // 旧服务未提供分类接口时，复用原宏观端点；网络错误交给页面重试。
    if ((error as {response?:{status?:number}}).response?.status !== 404) throw error
    const items = await getMacroMetrics(signal); return {items,summary:items}
  }
}
export const indicatorName = (code:string) => Object.values(categories).flatMap(category=>category.items).find(item=>item.code===code)?.name || Object.values(referencePages).flatMap(page=>page.links).find(item=>item.code===code&&item.name!==code)?.name || ({USINTR:'美国利率',USIRYY:'美国通胀率，同比'} as Record<string,string>)[code] || code
export const summaryCodes = ['CNGDPYY','CNINTR','CNIRYY','CNUR','CNBOT','CNGDG']
export const summaryTitles = ['GDP增长','利率','通胀率','失业率','贸易差额','政府债务对GDP占比']
