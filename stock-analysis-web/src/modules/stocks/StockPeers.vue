<script setup lang="ts">
import { ref,watch,onBeforeUnmount } from 'vue'
import { requestRaw } from '../../platform/http'
import { getPageQuote } from './stock-page-api'
import { stockNumber } from './stock-page-model'
import type { StockDetail } from './types'
const props=defineProps<{symbol:string;title:string}>()
interface Peer{name:string;symbol:string;detail?:StockDetail}
const peers=ref<Peer[]>([]),busy=ref(false)
let controller:AbortController|undefined,revision=0
// 对比卡片沿用保存的关联证券目录，报价另取各证券接口，不把历史价格当作现价。
watch(()=>props.symbol,async()=>{const id=++revision;controller?.abort();controller=new AbortController();const signal=controller.signal;peers.value=[];busy.value=true;try{const {data}=await requestRaw<{symbols:Record<string,{name:string;related?:string[]}>}>({baseURL:'/',url:'/static/data/symbol-detail-catalog.json',signal});const row=data.symbols[props.symbol.replace(':','-')];const related=(row?.related||[]).filter(slug=>data.symbols[slug]).slice(0,12);if(id!==revision)return;peers.value=related.map(slug=>({symbol:slug.replace('-',':'),name:data.symbols[slug]!.name}));await Promise.allSettled(peers.value.map(async peer=>{try{const response=await getPageQuote(peer.symbol,signal);if(id===revision)peer.detail=response.data}catch{/* 某一证券报价失败不移除关联证券卡片。 */}}))}catch{/* 没有保存关联目录时保留比较入口。 */}finally{if(id===revision)busy.value=false}},{immediate:true})
onBeforeUnmount(()=>{revision++;controller?.abort()})
</script>
<template><section class="stock-peers" :aria-busy="busy"><header><h2>与{{title}}比较</h2><RouterLink :to="`/chart/?symbol=${encodeURIComponent(symbol)}`">选择以比较 ＋</RouterLink></header><div class="peer-cards"><RouterLink v-for="peer in peers" :key="peer.symbol" :to="`/symbols/${peer.symbol.replace(':','-')}/`"><strong>{{peer.symbol.split(':')[1]}}</strong><span>{{peer.name}}</span><span>{{stockNumber(peer.detail?.quote.price)}} <small>{{peer.detail?.profile.currency}}</small></span><span :class="{'peer-up':(peer.detail?.quote.change_percent||0)>0,'peer-down':(peer.detail?.quote.change_percent||0)<0}">{{stockNumber(peer.detail?.quote.change_percent)}}{{peer.detail?.quote.change_percent!=null?'%':''}}</span></RouterLink><p v-if="!peers.length">{{busy?'加载中…':'暂无关联证券'}}</p></div></section></template>
<style scoped>
header{display:flex;justify-content:space-between;align-items:center;gap:16px;margin-bottom:24px}h2{font-size:20px;line-height:28px;font-weight:600;margin:0}a{color:inherit;text-decoration:none}header>a{font-size:14px}.peer-cards{display:flex;gap:16px;overflow:auto;scroll-snap-type:x proximity}.peer-cards>a{display:grid;gap:8px;padding:20px;min-width:160px;border:1px solid #787b8630;border-radius:12px;scroll-snap-align:start}.peer-cards>a:hover{border-color:#787b8680}.peer-cards strong{font-size:16px;font-weight:600}.peer-cards span{font-size:14px}.peer-cards small,.peer-cards p{color:var(--color-text-secondary)}.peer-up{color:#f23645}.peer-down{color:#089981}
</style>
