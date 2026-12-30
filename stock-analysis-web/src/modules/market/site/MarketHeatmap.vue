<script setup lang="ts">
import { computed } from 'vue'
import { percent, stockPath, type StockQuote } from './market-site-api'
const props=defineProps<{rows:StockQuote[]}>()
interface Tile {quote:StockQuote;x:number;y:number;w:number;h:number}
interface Region {name:string;x:number;y:number;w:number;h:number}
// 按市值递归分割矩形，面积保持真实比例；没有市值的证券不会生成误导面积。
const layout=computed(()=>{
  const tiles:Tile[]=[],regions:Region[]=[],grouped=new Map<string,StockQuote[]>()
  for(const quote of props.rows.filter(q=>(q.market_cap||0)>0)){const key=quote.parent_name || quote.industry || '其他';const members=grouped.get(key) || [];members.push(quote);grouped.set(key,members)}
  function split<T>(items:T[],weight:(item:T)=>number,draw:(item:T,x:number,y:number,w:number,h:number)=>void,x=0,y=0,w=100,h=100){
    if(!items.length)return
    if(items.length===1){draw(items[0]!,x,y,w,h);return}
    const total=items.reduce((sum,item)=>sum+weight(item),0);let n=1,left=weight(items[0]!)
    while(n<items.length-1&&left<total/2)left+=weight(items[n++]!)
    const ratio=left/total
    if(w>=h){split(items.slice(0,n),weight,draw,x,y,w*ratio,h);split(items.slice(n),weight,draw,x+w*ratio,y,w*(1-ratio),h)}
    else{split(items.slice(0,n),weight,draw,x,y,w,h*ratio);split(items.slice(n),weight,draw,x,y+h*ratio,w,h*(1-ratio))}
  }
  const groups=[...grouped].map(([name,rows])=>({name,rows:rows.sort((a,b)=>b.market_cap!-a.market_cap!),weight:rows.reduce((sum,q)=>sum+q.market_cap!,0)})).sort((a,b)=>b.weight-a.weight)
  split(groups,g=>g.weight,(group,x,y,w,h)=>{regions.push({name:group.name,x,y,w,h});split(group.rows,q=>q.market_cap!,(quote,tx,ty,tw,th)=>tiles.push({quote,x:tx,y:ty,w:tw,h:th}),x,y,w,h)})
  return {tiles,regions}
})
</script>
<template><div class="heatmap" :class="{empty:!layout.tiles.length}"><RouterLink v-for="tile in layout.tiles" :key="tile.quote.symbol" :to="stockPath(tile.quote.symbol)" :style="{left:tile.x+'%',top:tile.y+'%',width:tile.w+'%',height:tile.h+'%',background:tile.quote.change_percent==null?'#555':tile.quote.change_percent>0?'color-mix(in srgb,var(--color-up,#f23645) 82%,#000)':tile.quote.change_percent<0?'color-mix(in srgb,var(--color-down,#089981) 82%,#000)':'#555'}"><strong>{{tile.quote.code}}</strong><span>{{percent(tile.quote.change_percent)}}</span></RouterLink><span v-for="region in layout.regions" :key="region.name" class="heatmap-label" :style="{left:region.x+'%',top:region.y+'%',maxWidth:region.w+'%'}">{{region.name}}</span><p v-if="!layout.tiles.length">暂无市值数据</p></div></template>
<style scoped>.heatmap{height:440px;position:relative;overflow:hidden;border-radius:8px}.heatmap a{position:absolute;box-sizing:border-box;border:1px solid var(--color-bg-primary);display:flex;flex-direction:column;align-items:center;justify-content:center;color:white;text-decoration:none;overflow:hidden;font-size:12px;font-variant-numeric:tabular-nums;gap:3px;transition:filter .15s}.heatmap a:hover{filter:brightness(1.2);z-index:2;outline:2px solid #fff}.heatmap strong{font-weight:600}.heatmap.empty{height:140px}.heatmap-label{position:absolute;z-index:1;color:white;background:#0008;pointer-events:none;font-size:11px;line-height:18px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;padding:1px 4px;box-sizing:border-box}.heatmap p{padding:64px 0;text-align:center;color:var(--color-text-secondary);font-size:14px}</style>
