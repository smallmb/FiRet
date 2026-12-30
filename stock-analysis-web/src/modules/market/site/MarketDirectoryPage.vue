<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { TabsList, TabsRoot, TabsTrigger } from 'reka-ui'
import SiteFooter from '../../../layout/SiteFooter.vue'
import MarketSiteHeader from './MarketSiteHeader.vue'
import MarketDataTable from './MarketDataTable.vue'
import { marketData, type StockQuote, type MarketGroup, type Analysis } from './market-site-api'
const route=useRoute(),router=useRouter()
const sectors=computed(()=>route.path.includes('sectorandindustry-sector')), active=computed(()=>route.path.includes('market-movers-active'))
const market=computed(()=>route.query.market==='HKEX'?'HKEX':'CN'), offset=computed(()=>Math.max(0,Number(route.query.offset)||0))
const groups=ref<MarketGroup[]>([]),stocks=ref<StockQuote[]>([]),total=ref(0),busy=ref(false),error=ref(''),performance=ref(false),name=ref('')
const industrySelected=ref(false),sectorSelected=ref(false)
const title=computed(()=>name.value || (active.value?'行情':'板块和行业'))
const subtitle=computed(()=>name.value?`中国公司从事${industrySelected.value?'该行业':'该板块'}：${name.value}`:active.value?'交易最活跃的中国股票':sectors.value?'股票市场筛选器—中国':'股市行业—中国')
let abort:AbortController|undefined,version=0
const rankLinks=[['active','成交额'],['volume','成交量'],['volatile','波动'],['unusual','量比'],['gainers','涨幅'],['losers','跌幅']]
function query(extra:Record<string,unknown>){void router.push({path:route.path,query:{...route.query,...extra} as never})}
async function load(){
  abort?.abort();abort=new AbortController();const current=++version;busy.value=true;error.value='';name.value='';groups.value=[];stocks.value=[];total.value=0;industrySelected.value=false;sectorSelected.value=false
  const signal=abort.signal,params={market:market.value,offset:offset.value,limit:100}
  try {
    let industryId=route.query.industry_id,sectorId=route.query.sector_id
    // 兼容保存页面的英文路径，先从真实目录解析分类标识再请求成员。
    if(route.params.slug&&!industryId&&!sectorId){
      const slug=String(route.params.slug)
      if(sectors.value){const catalog=await marketData<MarketGroup[]>('sectors',{market:market.value},signal);const found=catalog.find(row=>row.source_code===slug||row.source_code?.endsWith('/'+slug)||slug==='producer-manufacturing'&&row.name==='制造业');if(!found)throw new Error('板块不存在');sectorId=found.sector_id}
      else{const catalog=await marketData<{industries:MarketGroup[]}>('industries',{market:market.value},signal);const names:Record<string,string>={'electrical-products':'电子设备'};const found=catalog.industries.find(row=>row.name===names[slug]||String(row.industry_id)===slug);if(!found?.industry_id)throw new Error('行业不存在');industryId=found.industry_id}
    }
    industrySelected.value=Boolean(industryId);sectorSelected.value=Boolean(sectorId)
    if(active.value){const data=await marketData<Analysis>('analysis',{...params,rank:route.query.rank || 'active',include_rankings:true,include_heatmap:false},signal);if(current!==version)return;stocks.value=data.page_rows || [];groups.value=[];total.value=data.total || 0}
    else if(industryId){const data=await marketData<{industry:MarketGroup;items:StockQuote[];total:number}>(`industries/${encodeURIComponent(String(industryId))}/stocks`,params,signal);if(current!==version)return;name.value=data.industry.name;stocks.value=data.items;groups.value=[];total.value=data.total}
    else if(sectors.value&&!sectorId){const data=await marketData<MarketGroup[]>('sectors',params,signal);if(current!==version)return;groups.value=data;stocks.value=[];total.value=data.length}
    else {const data=await marketData<{industries:MarketGroup[];sector?:MarketGroup}>('industries',{...params,...(sectorId?{sector_id:sectorId}:{})},signal);if(current!==version)return;groups.value=data.industries;stocks.value=[];name.value=data.sector?.name || '';total.value=groups.value.length}
    if(!active.value&&!industryId){const data=await marketData<Analysis>('analysis',{...params,include_rankings:false,include_heatmap:false,...(sectorId?{sector_id:name.value||sectorId}:{})},signal);if(current!==version)return;const aggregate=sectors.value&&!sectorId?data.sectors:data.industries;groups.value=groups.value.map(group=>({...aggregate?.find(item=>item.name===group.name),...group,...Object.fromEntries(Object.entries(aggregate?.find(item=>item.name===group.name)||{}).filter(([key])=>key.startsWith('return_')))}));if(sectorId){stocks.value=data.page_rows || [];total.value=data.total || 0}}
  } catch (err) {if(!signal.aborted&&current===version){console.warn('[MarketDirectoryPage] Failed to load directory:',err);error.value='暂时无法加载，请重试'}} finally {if(current===version)busy.value=false}
}
// 目录接口使用数值分类标识，分析接口按板块名称筛选，不能混用两种标识。
// 同一路由切换参数会取消旧请求，避免慢响应覆盖最新目录。
watch(()=>route.fullPath,load,{immediate:true})
watch(title,value=>{document.title=`${value} — 中国股票 — FiReT`},{immediate:true})
onBeforeUnmount(()=>abort?.abort())
</script>
<template>
  <main class="market-directory" data-vue-page="market-directory" :aria-busy="busy"><MarketSiteHeader :title="title" stocks/><h2>{{subtitle}}</h2><div class="directory-controls"><TabsRoot v-if="active" :model-value="String(route.query.rank || 'active')" @update:model-value="query({rank:String($event),offset:0})"><TabsList class="tabs" aria-label="排行"><TabsTrigger v-for="[rank,label] in rankLinks" :key="rank" :value="rank">{{label}}</TabsTrigger></TabsList></TabsRoot><TabsRoot v-else :model-value="performance ? 'performance' : 'overview'" @update:model-value="performance = String($event) === 'performance'"><TabsList class="tabs" aria-label="显示指标"><TabsTrigger value="overview">概览</TabsTrigger><TabsTrigger value="performance">表现</TabsTrigger></TabsList></TabsRoot></div><p v-if="error" role="alert">{{error}} <button @click="load">重试</button></p><MarketDataTable v-if="active||industrySelected" :stocks="stocks" :busy="busy" :market="market"/><MarketDataTable v-else :groups="groups" :busy="busy" :sectors="sectors&&!route.query.sector_id&&!route.params.slug" :performance="performance" :market="market"/><template v-if="sectorSelected"><h2 class="members-heading">成分股</h2><MarketDataTable :stocks="stocks" :busy="busy" :market="market"/></template><nav v-if="active||industrySelected||sectorSelected" class="pagination" aria-label="分页"><button :disabled="offset===0||busy" @click="query({offset:Math.max(0,offset-100)})">上一页</button><span>{{total?offset+1:0}}–{{Math.min(offset+100,total)}} / {{total}}</span><button :disabled="offset+100>=total||busy" @click="query({offset:offset+100})">下一页</button></nav><SiteFooter/></main>
</template>
<style scoped>
.market-directory{min-height:100vh;background:var(--color-bg-primary,#000);color:var(--color-text-primary);padding:0 40px;font-family:-apple-system,BlinkMacSystemFont,'Trebuchet MS',Roboto,Arial,sans-serif}.market-directory h2{font-size:28px;line-height:36px;font-weight:600;margin:0 0 24px}.market-directory .members-heading{margin-top:48px}.directory-controls{display:flex;align-items:center;justify-content:space-between;gap:20px;margin:0 0 18px}.tabs{display:inline-flex;align-items:center;gap:6px;overflow:auto;white-space:nowrap}.tabs button{background:none;border:0;border-radius:8px;font-size:15px;line-height:20px;color:var(--color-text-secondary,#787b86);padding:8px 14px;cursor:pointer}.tabs button[aria-selected=true]{background:var(--control-selected,#e3e3e3);color:var(--color-text-primary);font-weight:600}.pagination button{background:var(--color-bg-primary);color:inherit;border:1px solid #787b8640;border-radius:8px;padding:9px 14px}.pagination{display:flex;justify-content:center;align-items:center;gap:24px;margin:32px 0;font-size:14px}.pagination button:disabled{opacity:.4}@media(min-width:1920px){.market-directory{padding-inline:100px}}@media(max-width:767px){.market-directory{padding-inline:20px}.market-directory h2{font-size:28px;line-height:36px;font-weight:600;margin:0 0 24px}.market-directory .members-heading{margin-top:48px}.directory-controls{flex-wrap:wrap}.tabs{gap:20px;max-width:100%}}
</style>
