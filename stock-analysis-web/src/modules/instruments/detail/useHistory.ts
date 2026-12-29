import { computed, onBeforeUnmount, ref, shallowRef } from 'vue'
import { getPageBars } from '../../stocks/stock-page-api'
import { getInstrumentBars } from '../instrument-api'
import type { StockBar, StockBarsResult } from '../../stocks/types'
import { toChartTime } from '../../market/chart-time'

// 以真实交易时间升序绘图。无效价格不进入涨幅、均线或最新价的计算。
export type PricePoint = Pick<StockBar,'time'|'close'> & Partial<Pick<StockBar,'open'|'high'|'low'>>
export function orderedBars<T extends PricePoint>(rows: T[]) {
  const map = new Map<number, T>()
  for (const row of rows) {
    const time = toChartTime(row.time)
    const epoch = typeof time === 'number' ? time : Date.parse(time)/1000
    if (Number.isFinite(epoch) && Number.isFinite(row.close)) map.set(epoch,row)
  }
  return [...map.entries()].sort(([a],[b]) => a-b).map(([,row])=>row)
}

// 优先使用可绘制的真实分钟线。快照单独转换为价格点，单个采样点用独立标记展示，不补造趋势。
export function sessionPoints(session?:StockBarsResult):PricePoint[] {
  if(session?.bars.length)return session.bars
  const points = orderedBars((session?.quote_points??[])
    .filter(p=>p.value>0 && p.time.slice(0,10)===session?.session_date)
    .map(p=>({time:p.time,close:p.value})))
  return points
}

export function useHistory(symbol:string, index:boolean) {
  const daily = shallowRef<StockBar[]>([])
  const minute = shallowRef<StockBarsResult>()
  const adjusted = shallowRef<StockBar[]>([])
  const mode = ref('none')
  const busy = ref(false)
  const error = ref('')
  const history = computed(()=>mode.value==='none'?daily.value:adjusted.value)
  let current:AbortController | undefined
  async function load(adjust = mode.value) {
    current?.abort()
    current = new AbortController()
    const {signal} = current
    busy.value = true
    error.value = ''
    mode.value = adjust
    adjusted.value = []
    const day = index ? getInstrumentBars(symbol,'全部',signal) : getPageBars(symbol,'1D',adjust,signal)
    const intraday = adjust !== 'none' ? undefined : index ? getInstrumentBars(symbol,'1天',signal,true) : getPageBars(symbol,'1m','none',signal,true,true)
    // 分时先完成即可绘制首屏，不等待整个日线历史。
    const session = intraday?.then(({data})=>{
      if(!signal.aborted && data) minute.value = {...data,bars:orderedBars(data.bars ?? [])}
    })
    const [long] = await Promise.allSettled([day,session])
    if (signal.aborted) return
    if (long.status === 'fulfilled') {
      const data = orderedBars(long.value.data.bars ?? [])
      if (adjust === 'none') daily.value = data
      else adjusted.value = data
    } else error.value = '该口径的日线暂不可用'
    busy.value = false
  }
  void load()
  // 新订阅等待独立采集器回填时仅轮询分钟接口，避免每次重复读取全部日线。
  let pending = false
  const retry = window.setInterval(async () => {
    const currentSession = minute.value
    if (index || document.hidden || busy.value || mode.value!=='none' || pending ||
        !currentSession || currentSession.bars.length || currentSession.market_status !== 'open') return
    const signal = current?.signal
    if (!signal || signal.aborted) return
    pending = true
    try {
      const {data} = await getPageBars(symbol,'1m','none',signal,true,true)
      if (!signal.aborted && data?.symbol === symbol && data.bars?.length) {
        minute.value = {...data, bars:orderedBars(data.bars)}
      }
    } catch { /* 继续显示已发布快照，下轮继续读取。 */ }
    finally { pending = false }
  }, 10000)
  // 日线与分时独立保存。刷新失败保留上次成功的时间和数值。
  const timer = window.setInterval(()=>{ if(!document.hidden && !busy.value && mode.value==='none') void load() },60000)
  onBeforeUnmount(()=>{ current?.abort(); clearInterval(timer); clearInterval(retry) })
  return { daily,history,minute,busy,error,mode,load }
}
export type HistoryState = ReturnType<typeof useHistory>
