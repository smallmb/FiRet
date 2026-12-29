// 仅使用后端行情聚合日线、周线及月线。
import type { Candle } from './chart-painter'
export interface ChartSnapshot {currency:string;ticker:string;name:string;exchange:string;quote:{last:number;change_percent:number;volume?:number;bid?:number;ask?:number};fundamentals?:Record<string,string|number|null>;bars:{date:string;open:number;high:number;low:number;close:number;volume:number}[]}
export interface WorkSymbol {ticker:string;name:string;price:number;change:number;color:string;exchange:string;snapshot?:ChartSnapshot}
export function buildCandles(symbol:WorkSymbol,timeframe:string):Candle[]{
 if(symbol.snapshot){
  const grouped=new Map<string,ChartSnapshot['bars'][number]>()
  if(timeframe==='1W'||timeframe==='1M'){
   for(const row of symbol.snapshot.bars){const date=new Date(row.date+'T00:00:00Z');if(timeframe==='1W')date.setUTCDate(date.getUTCDate()-((date.getUTCDay()+6)%7));const key=timeframe==='1M'?row.date.slice(0,7):date.toISOString().slice(0,10),previous=grouped.get(key);if(previous){previous.close=row.close;previous.high=Math.max(previous.high,row.high);previous.low=Math.min(previous.low,row.low);previous.volume+=row.volume}else grouped.set(key,{...row})}
  }
  const rows=grouped.size?[...grouped.values()]:symbol.snapshot.bars
  return rows.map(row=>({...row,date:new Date(row.date+'T00:00:00Z')}))
 }
 return []
}
