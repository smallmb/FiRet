<script setup lang="ts">
import {onBeforeUnmount,onMounted,ref,watch} from 'vue'
import StockBreadcrumbs from './StockBreadcrumbs.vue'
import StockQuoteHeader from './StockQuoteHeader.vue'
import StockDetailTabs from './StockDetailTabs.vue'
import {getStockHeader,type StockHeaderPayload} from './header-api'
const props=defineProps<{symbol:string;slug:string;tab:string}>()
const payload=ref<StockHeaderPayload>(),busy=ref(false),error=ref('')
let controller:AbortController|undefined,revision=0,timer:ReturnType<typeof setTimeout>|undefined
// 同证券页签切换只更新选中态；切换股票时清理旧资料，并取消过期响应。
function scheduleNext(){
  if(timer)clearTimeout(timer)
  const delay=payload.value?.data.quote?.market_status==='open'?20000:60000
  timer=setTimeout(()=>{refresh();scheduleNext()},delay)
}
async function load(clear=false){const id=++revision;controller?.abort();const current=controller=new AbortController();if(clear)payload.value=undefined;busy.value=true;error.value='';try{const result=await getStockHeader(props.symbol,current.signal);if(id===revision){if(result.data.profile.symbol!==props.symbol)throw new Error('证券身份不匹配');payload.value=result}}catch(err){if(id===revision&&!current.signal.aborted){console.warn('[StockDetailHeader] Failed to load header:',err);error.value='行情资料暂不可用'}}finally{if(id===revision)busy.value=false}}
function refresh(){if(!document.hidden&&!busy.value)void load()}
watch(()=>props.symbol,()=>void load(true),{immediate:true})
onMounted(()=>{scheduleNext();document.addEventListener('visibilitychange',refresh)})
onBeforeUnmount(()=>{revision++;controller?.abort();if(timer)clearTimeout(timer);document.removeEventListener('visibilitychange',refresh)})
</script>
<template><div class="stock-detail-header" data-vue-stock-header :data-stock-symbol="symbol"><StockBreadcrumbs :profile="payload?.data.profile" :slug="slug"/><StockQuoteHeader :symbol="symbol" :payload="payload" :busy="busy" :error="error"/><StockDetailTabs :slug="slug" :tab="tab"/></div></template>
