<script setup lang="ts">
import { ref, watch } from 'vue'
import { AreaSeries, CandlestickSeries, createChart, LineStyle, ColorType, type IPriceLine, type Time, type UTCTimestamp } from 'lightweight-charts'
import { buildTradingSessionWhitespace, toChartTime } from '../../market/chart-time'
import { animateChartReveal, animateLogicalRange, cancelRangeAnimation, type LogicalRange } from '../../charts/chart-transition'
import type { PricePoint } from './useHistory'
import type { StockBarsResult } from '../../stocks/types'
import { stockNumber } from '../../stocks/stock-page-model'

const props = defineProps<{symbol:string; rows:PricePoint[]; visibleRange?:LogicalRange; session?:StockBarsResult; baseline?:number|null; candles:boolean}>()
const host = ref<HTMLElement>()
const hovered = ref<{row:PricePoint; x:number; y:number}>()
const dateLabel = new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',year:'numeric',month:'short',day:'numeric'})
const tag = ref<HTMLAnchorElement>()
const clock = new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',hour:'2-digit',minute:'2-digit',hourCycle:'h23'})
function timeKey(value:string|number) {
  const t = toChartTime(value)
  return (typeof t==='number' ? t : Date.parse(t)/1000) as UTCTimestamp
}
function label(time:Time) {
  return props.session?clock.format(Number(time)*1000):new Date(Number(time)*1000).toISOString().slice(0,10)
}
function download() { tag.value?.click() }
defineExpose({ download })
// 交易日留白只影响横轴。缺失的分钟不填零、不插值。
watch(host,(element,_,cleanup)=>{
  if(!element)return
  const chart=createChart(element,{
    autoSize:true,handleScale:false,handleScroll:false,
    crosshair:{
      vertLine:{color:'#86899390',width:1,style:LineStyle.Solid,labelVisible:false},
      horzLine:{visible:false,labelVisible:false}
    },
    layout:{background:{type:ColorType.Solid,color:'transparent'},fontFamily:getComputedStyle(element).fontFamily,attributionLogo:false},
    timeScale:{borderVisible:false,minBarSpacing:0.02},
    rightPriceScale:{borderVisible:false,entireTextOnly:true,scaleMargins:{top:0.07,bottom:0.07}},
    localization:{priceFormatter:(value:number)=>stockNumber(value),locale:'zh-CN',timeFormatter:label},
  })
  // 参考线与行情共同参与纵轴缩放，避免跳空时昨收标记被裁切。
  const autoscaleInfoProvider:import('lightweight-charts').AutoscaleInfoProvider = original=>{
    const info=original()
    const previous=props.session?.previous_close
    if(info?.priceRange && previous!=null && Number.isFinite(previous)){
      info.priceRange.minValue=Math.min(previous,info.priceRange.minValue)
      info.priceRange.maxValue=Math.max(previous,info.priceRange.maxValue)
    }
    return info
  }
  let reference:IPriceLine|undefined
  const area=chart.addSeries(AreaSeries,{lineWidth:2,priceLineVisible:false,autoscaleInfoProvider})
  const candles=chart.addSeries(CandlestickSeries,{borderVisible:false,priceLineVisible:false,autoscaleInfoProvider})
  // 昨收文字和价格分别绘制在图内和右轴，按图表字号计算整块标签的悬停范围。
  const closeTitle='上个收盘'
  const fontSize=chart.options().layout.fontSize
  const titleWidth=fontSize*(closeTitle.length+1)
  const labelHeight=fontSize*(1+2*2.5/12) // 图表默认字号为 12 像素，上下各留 2.5 像素。
  let pointer:PointerEvent|undefined
  let hoverFrame=0
  function setCloseLine(visible:boolean) {
    if(reference && reference.options().lineVisible!==visible)reference.applyOptions({lineVisible:visible})
    if(visible)hovered.value=undefined
  }
  function hideCloseLine() {
    pointer=undefined
    setCloseLine(false)
  }
  const onPointerMove=(event:PointerEvent)=>{
    if(!reference||event.pointerType==='touch')return hideCloseLine()
    const bounds=element.getBoundingClientRect()
    if(event.clientX-bounds.left<chart.timeScale().width()-titleWidth||event.clientX>=bounds.right)return hideCloseLine()
    pointer=event
    const closeY=area.priceToCoordinate(reference.options().price)
    const last=props.rows.at(-1)?.close
    if(closeY==null||last==null)return hideCloseLine()
    // 两个价格相近时，图表会把昨收标签移到最新价标签上方或下方。
    const lastY=area.priceToCoordinate(last)
    const labelY=lastY!=null && Math.abs(closeY-lastY)<labelHeight
      ? lastY+(closeY>lastY?labelHeight:-labelHeight) : closeY
    setCloseLine(Math.abs(event.clientY-bounds.top-labelY)<=labelHeight/2)
  }
  element.addEventListener('pointermove',onPointerMove)
  element.addEventListener('pointerleave',hideCloseLine)
  element.addEventListener('pointercancel',hideCloseLine)
  const lookup=new Map<number,PricePoint>()
  const theme=ref(0)
  const observer=new MutationObserver(()=>theme.value++)
  observer.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']})
  let visibleCount = 0
  let lastSeriesKey = ''
  // 最后一笔真实价格不是交易日终点。显式指定全部分钟位置，尺寸变化后仍保留右侧留白。
  function fitTimeline(animate = false) {
    if (props.session && visibleCount > 1) {
      cancelRangeAnimation(chart)
      chart.timeScale().setVisibleLogicalRange({from: 0, to: visibleCount - 1})
    } else if (props.visibleRange && visibleCount > 1) {
      const target = {
        from: Math.max(0, Math.min(props.visibleRange.from, visibleCount - 1)),
        to: Math.max(0, Math.min(props.visibleRange.to, visibleCount - 1)),
      }
      if (animate) animateLogicalRange(chart, target, { duration: 480 })
      else {
        cancelRangeAnimation(chart)
        chart.timeScale().setVisibleLogicalRange(target)
      }
    } else {
      cancelRangeAnimation(chart)
      chart.timeScale().fitContent()
    }
  }
  const stop=watch(()=>[props.rows,props.visibleRange,props.candles,props.session,props.baseline,theme.value],()=>{
    hovered.value=undefined
    const style=getComputedStyle(element)
    const up=style.getPropertyValue('--stock-rise').trim(),down=style.getPropertyValue('--stock-fall').trim()
    const grid={visible:false}
    const last=props.rows.at(-1)?.close
    const base=props.baseline??props.rows[props.visibleRange?.from ?? 0]?.close
    const color=last==null||base==null||last===base?style.color:last>base?up:down
    if(reference){area.removePriceLine(reference);reference=undefined}
    if(props.session?.previous_close!=null && !props.candles){
      reference=area.createPriceLine({price:props.session.previous_close,color:'#808080',lineWidth:1,lineStyle:LineStyle.Dotted,
        title:closeTitle,axisLabelVisible:true,lineVisible:false})
    }
    chart.applyOptions({layout:{textColor:style.color},grid:{vertLines:grid,horzLines:grid},timeScale:{
      timeVisible:!!props.session, secondsVisible:false, fixRightEdge:false,
      fixLeftEdge:!!props.session, ignoreWhitespaceIndices:false, tickMarkFormatter:props.session?label:()=>null,
    }})
    area.applyOptions({visible:!props.candles,pointMarkersVisible:props.rows.length===1,lineColor:color,topColor:color.startsWith('#')?color+'50':'transparent',bottomColor:'transparent'})
    candles.applyOptions({visible:props.candles,upColor:up,downColor:down,wickUpColor:up,wickDownColor:down})

    const firstRowTime = props.rows[0]?.time ?? ''
    const lastRowTime = props.rows.at(-1)?.time ?? ''
    const seriesKey = `${props.symbol}|${props.session ? '1m' : '1d'}|${props.candles ? 'c' : 'a'}|${props.rows.length}|${firstRowTime}|${lastRowTime}|${props.session?.session_date ?? ''}`
    if (seriesKey === lastSeriesKey && visibleCount > 0) {
      // 同一日线序列内切换时间窗口（如 5天 ↔ 1个月 ↔ 1年 ↔ 全部）：平滑缩放可视区间，纵轴实时自适应。
      fitTimeline(true)
    } else {
      const hadPrevious = lastSeriesKey !== ''
      lastSeriesKey = seriesKey
      lookup.clear()
      const timeline=new Set<UTCTimestamp>()
      for (const row of props.rows) {
        const time=timeKey(row.time)
        timeline.add(time)
        lookup.set(time,row)
      }
      const session=props.session
      // 早盘、午休和采样报价共用整日坐标，避免最新数据点被拉到收盘位置。
      if(session)for(const point of buildTradingSessionWhitespace(props.rows,[],session.session_date,props.symbol.startsWith('HKEX:')?'HK':'CN')){
        timeline.add(timeKey(point.time))
      }
      const times=[...timeline].sort((a,b)=>a-b)
      area.setData(props.candles?[]:times.map(time=>lookup.has(time)?{time,value:lookup.get(time)!.close}:{time}))
      candles.setData(!props.candles?[]:times.map(time=>{
        const row=lookup.get(time)
        return row && row.open!=null && row.high!=null && row.low!=null?{time,open:row.open,high:row.high,low:row.low,close:row.close}:{time}
      }))
      visibleCount = times.length
      fitTimeline(false)
      if (hadPrevious) animateChartReveal(host.value)
    }
    // 行情自动刷新后，按新坐标重新判断停留在右轴附近的鼠标。
    if(pointer){
      cancelAnimationFrame(hoverFrame)
      hoverFrame=requestAnimationFrame(()=>{if(pointer)onPointerMove(pointer)})
    }
  },{immediate:true})
  // 跟随十字线定位报价，靠近价格轴时向左展开，离开有效交易点即隐藏。
  chart.subscribeCrosshairMove(({point,time})=>{
    const row=lookup.get(Number(time))
    const width=chart.timeScale().width()
    const height=chart.panes()[0]?.getHeight()??element.clientHeight
    if(reference?.options().lineVisible||!row||!point||point.x<0||point.x>width||point.y<0||point.y>height){
      hovered.value=undefined
      return
    }
    const boxWidth=props.candles?146:110
    const boxHeight=props.candles?140:72
    const x=point.x+boxWidth+10>width?point.x-boxWidth-8:point.x+8
    hovered.value={row,x:Math.max(0,x),y:Math.max(0,Math.min(point.y-boxHeight/2,height-boxHeight))}
  })
  const resize=new ResizeObserver(()=>fitTimeline(false))
  resize.observe(element)
  const anchor=tag.value!
  const capture=()=>{anchor.href=chart.takeScreenshot().toDataURL('image/png')}
  anchor.addEventListener('click',capture)
  cleanup(()=>{
    cancelRangeAnimation(chart)
    cancelAnimationFrame(hoverFrame)
    element.removeEventListener('pointermove',onPointerMove)
    element.removeEventListener('pointerleave',hideCloseLine)
    element.removeEventListener('pointercancel',hideCloseLine)
    stop();observer.disconnect();resize.disconnect();anchor.removeEventListener('click',capture);chart.remove()
  })
},{flush:'post'})
</script>
<template>
  <div class="relative min-h-64" @pointerleave="hovered=undefined">
    <div ref="host" class="absolute inset-0" role="img" :aria-label="symbol+'走势'"/>
    <div v-if="hovered" role="tooltip" class="pointer-events-none absolute top-0 left-0 z-10 rounded-md bg-hint px-2 py-1.5 text-center text-xs leading-5 whitespace-nowrap text-subtle shadow-lg"
      :class="candles?'w-[146px]':'w-[110px]'" :style="{transform:'translate('+hovered.x+'px,'+hovered.y+'px)'}">
      <strong class="block text-sm text-ink">{{ stockNumber(hovered.row.close) }}</strong>
      <template v-if="candles">
        <div v-for="[key,val] in [['开盘',hovered.row.open],['最高',hovered.row.high],['最低',hovered.row.low]]" :key="String(key)" class="flex justify-between gap-2">
          <span>{{ key }}</span><span class="text-ink">{{ stockNumber(val) }}</span>
        </div>
      </template>
      <div>{{ dateLabel.format(timeKey(hovered.row.time)*1000) }}</div>
      <div v-if="session">{{ label(timeKey(hovered.row.time)) }} UTC+8</div>
    </div>
    <a ref="tag" hidden :download="symbol.replace(':','-')+'.png'"/>
  </div>
</template>
