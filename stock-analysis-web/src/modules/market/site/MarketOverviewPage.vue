<script setup lang="ts">
import { ChevronRight } from '@lucide/vue'
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import SiteFooter from '../../../layout/SiteFooter.vue'
import MarketSectionTabs from '../MarketSectionTabs.vue'
import ChinaIndexMap from '../ChinaIndexMap.vue'
import { getRegionalIndices, type IndexQuote } from '../index-quote-api'
import { requestRaw } from '../../../platform/http'
import MarketSiteHeader from './MarketSiteHeader.vue'
import StockQuoteRows from './StockQuoteRows.vue'
import MarketPriceChart from './MarketPriceChart.vue'
import MarketBreadth from './MarketBreadth.vue'
import MarketHeatmap from './MarketHeatmap.vue'
import MarketMacroSummary from './MarketMacroSummary.vue'
import content from './market-content.json'
import { marketData, number, percent, tone, stockPath, type StockQuote, type MarketGroup, type Analysis, type Breadth, type MarketNews, type MacroSeries } from './market-site-api'
const route=useRoute(),router=useRouter(),china=computed(()=>route.path.includes('/china/')),market=computed(()=>route.query.market==='HKEX'?'HKEX':'CN')
const indices=ref<IndexQuote[]>([]),selected=ref('SSE:000001'),sectors=ref<MarketGroup[]>([]),analysis=ref<Analysis|null>(null),movers=ref<Record<string,StockQuote[]>>({}),trends=ref<StockQuote[]>([]),breadth=ref<Breadth|null>(null),news=ref<MarketNews[]>([]),macro=ref<MacroSeries[]>([]),etfs=ref<StockQuote[]>([]),busy=ref(false),errors=ref<string[]>([])
const elements=reactive<Record<string,HTMLElement|null>>({})
const sectionDefinitions=computed(()=>china.value?[['summary','主要指数'],['stocks','中国股票'],['government-bond','政府债券'],['corporate-bonds','公司债券'],['etfs','交易型基金'],['economy','中国经济']]:[['summary','市场摘要'],['trends','社区趋势'],['movers','热门榜'],['collections','股票集合'],['news','新闻'],['heatmap','板块热图']])
const sections=computed(()=>sectionDefinitions.value.map(([id,title])=>({id:id!,title:title!,element:elements[id!] || null})))
const sectorPerformance=computed(()=>sectors.value.map(s=>({...s,return_1m:s.return_1m ?? analysis.value?.sectors?.find(g=>g.name===s.name)?.return_1m})).filter(s=>s.return_1m!=null).sort((a,b)=>b.return_1m!-a.return_1m!).slice(0,6))
const collections=[['all-stocks','所有股票'],['gainers','涨幅榜'],['losers','最大输家'],['large-cap','大盘股'],['small-cap','小盘股'],['largest-employers','最大雇主'],['high-dividend','高股息'],['highest-net-income','最高净收入'],['highest-cash','最多现金'],['highest-profit-per-employee','员工人均利润最高'],['highest-revenue-per-employee','员工人均收入最高'],['active','最活跃'],['unusual-volume','异常成交量'],['most-volatile','最大波动'],['high-beta','高贝塔'],['best-performing','最佳表现'],['highest-revenue','最高收入'],['most-expensive','最昂贵'],['penny-stocks','低价股'],['overbought','超买'],['oversold','超卖'],['ath','历史高点'],['atl','历史低点'],['52wk-high','52周最高'],['52wk-low','52周最低']]
const macroGroups=[['GDP',['gdp_annual','gdp','gni_annual','gdp_per_capita','gdp_yoy','gdp_nominal_yoy']],['政府部门',['gov_revenue','gov_budget_spending','gov_budget_balance','central_debt_gdp']],['价格',['cpi_mom','cpi_yoy','ppi_yoy','cpi_index']],['劳动',['employment','registered_unemployment','unemployment','average_wage']]] as const
let abort:AbortController|undefined,timer:ReturnType<typeof setInterval>|undefined,version=0,loading=false
const overviewQuote=computed(()=>indices.value.find(q=>q.symbol===selected.value))
const query=computed(()=>market.value==='HKEX'?{market:'HKEX'}:{})
// 市场摘要可能返回数字编号或完整新闻编号，缺失时保留股票分类。
function newsLink(item: MarketNews) {
  const id = String(item.id || item.article_id || '')
  if (!id) return '/news/markets/stocks/'
  return { path: '/news-flow/', query: { article: /^\d+$/.test(id) ? 'rss-' + id : id } }
}
function link(path:string,extra:Record<string,string>={}){return {path:'/markets/stocks-china/'+path,query:{...query.value,...extra}}}
function setElement(id:string,element:unknown){elements[id]=element instanceof HTMLElement?element:null}
function groupRows(codes:readonly string[]){
  const groupIndex=macroGroups.findIndex(([,keys])=>keys===codes)
  const saved=content[['economy-gdp','economy-government','economy-price','economy-labor'][groupIndex] as 'economy-gdp'] || []
  return saved.map(row=>{const symbol=row.href.match(/ECONOMICS-([^/]+)/)?.[1] || '';const code=Object.keys(macroSymbols).find(key=>macroSymbols[key]===symbol);return (code?macro.value.find(item=>item.code===code):undefined) || {code:symbol,name:row.name,unit:'',points:[]} as MacroSeries})
}
function jump(id:string){const element=elements[id];if(!element)return;const offset=(parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--site-header-height'))||64)+100;window.scrollTo({top:Math.max(0,element.getBoundingClientRect().top+window.scrollY-offset),behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})}
const macroSymbols:Record<string,string>={gdp_annual:'CNGDP',gni_annual:'CNGNP',gdp_per_capita:'CNGDPPC',gdp_yoy:'CNGDPYY',gdp_nominal_yoy:'CNFYGDPG',gov_revenue:'CNGR',gov_budget_spending:'CNGSP',gov_budget_balance:'CNGBV',cpi_mom:'CNIRMM',cpi_yoy:'CNIRYY',ppi_yoy:'CNPPIYY',cpi_index:'CNCPI',employment:'CNEMP',registered_unemployment:'CNUP',unemployment:'CNUR',average_wage:'CNWAG'}
async function load(reset=false){
  if(loading&&!reset)return
  // 切换市场时清空上一市场数据，避免失败响应留下大陆与香港混杂的内容。
  if(reset){abort?.abort();abort=new AbortController();version++;indices.value=[];sectors.value=[];analysis.value=null;movers.value={};trends.value=[];breadth.value=null;news.value=[];macro.value=[];etfs.value=[];selected.value=market.value==='HKEX'?'HKEX:HSI':'SSE:000001'}
  if(!abort)abort=new AbortController()
  loading=true;busy.value=true;errors.value=[];const current=version,signal=abort.signal,params={market:market.value}
  // 各模块独立完成，保留上一次成功数据；慢接口不会阻塞整个页面。
  const task=async<T,>(id:string,request:Promise<T>,assign:(data:T)=>void)=>{try{const data=await request;if(current===version&&!signal.aborted)assign(data)}catch(err){if(current===version&&!signal.aborted){console.warn('[MarketOverview] Failed to load section:',id,err);errors.value.push(id)}}}
  await Promise.allSettled([
    task('指数',getRegionalIndices(market.value,signal),d=>{indices.value=d.data.indices;if(!indices.value.some(q=>q.symbol===selected.value))selected.value=indices.value[0]?.symbol || (market.value==='HKEX'?'HKEX:HSI':'SSE:000001')}),
    task('榜单',marketData<Record<string,StockQuote[]>>('movers',{...params,limit:6},signal),d=>{movers.value=d}),
    task('板块',marketData<MarketGroup[]>('sectors',params,signal),d=>{sectors.value=d}),
    task('分析',marketData<Analysis>('analysis',{...params,limit:100,include_rankings:true,include_heatmap:true},signal),d=>{analysis.value=d;sectors.value=sectors.value.map(s=>({...s,return_1m:s.return_1m ?? d.sectors?.find(g=>g.name===s.name)?.return_1m}))}),
    task('市场广度',marketData<Breadth>('breadth',params,signal),d=>{breadth.value=d}),
    task('社区趋势',marketData<{items:StockQuote[]}>('community-trends',params,signal),d=>{trends.value=d.items || []}),
    task('新闻',marketData<MarketNews[]>('news',params,signal),d=>{news.value=d}),
    ...(china.value?[task('ETF',requestRaw<{data:{items:StockQuote[]}}>({url:'/stocks/quotes',params:{symbols:content['country-top-etfs-most-traded'].map(row=>row.href.match(/\/symbols\/([^/]+)/)?.[1]?.replace('-',':')).filter(Boolean).join(',')},signal}),d=>{etfs.value=d.data.data.items || []}),task('经济',marketData<MacroSeries[]>('macro',{},signal),d=>{macro.value=d})]:[]),
  ])
  if(current===version){busy.value=false;loading=false}
}
function visible(){if(!document.hidden)void load()}
watch(()=>`${route.path}|${market.value}`,()=>{document.title=`${china.value?'中国市场':'中国股票'} — FiReT`;void load(true)})
onMounted(()=>{document.title=`${china.value?'中国市场':'中国股票'} — FiReT`;void load(true);timer=setInterval(visible,30_000);document.addEventListener('visibilitychange',visible)

})
onBeforeUnmount(()=>{version++;abort?.abort();if(timer)clearInterval(timer);document.removeEventListener('visibilitychange',visible)})
</script>
<template>
  <main class="market-overview" data-vue-page="market-overview" :aria-busy="busy">
    <MarketSiteHeader :title="china?'中国':'概览'" :stocks="!china"/><MarketSectionTabs :sections="sections"/>
    <div class="market-selector"><button :aria-pressed="market==='CN'" @click="router.replace({path:route.path,query:{}})">中国大陆</button><button :aria-pressed="market==='HKEX'" @click="router.replace({path:route.path,query:{market:'HKEX'}})">中国香港</button></div>
    <nav class="overview-capsules" aria-label="市场分区"><button v-for="[id,title] in sectionDefinitions" :key="id" @click="jump(id!)">{{title}}</button></nav>
    <section id="summary" :ref="e=>setElement('summary',e)"><h2>{{china?'主要指数':'市场摘要'}}</h2>
      <div v-if="china" class="index-summary"><div class="index-map"><ChinaIndexMap :quotes="indices"/></div><div class="index-panel"><div class="index-picker" role="tablist" aria-label="指数"><button v-for="q in indices" :key="q.symbol" role="tab" :aria-selected="selected===q.symbol" @click="selected=q.symbol">{{q.name}}</button></div><div class="index-price"><RouterLink :to="stockPath(selected)+'?view=index'">{{overviewQuote?.name || '指数'}} <ChevronRight class="inline-block align-middle" :size="18" aria-hidden="true" /></RouterLink><strong>{{number(overviewQuote?.price)}} <small>点</small></strong><span :class="tone(overviewQuote?.change_percent)">{{percent(overviewQuote?.change_percent)}}</span></div><MarketPriceChart :symbol="selected"/></div></div>
      <div v-else class="summary-grid"><article><h3>板块表现，1个月</h3><RouterLink v-for="group in sectorPerformance" :key="group.sector_id" class="sector-performance" :to="link('sectorandindustry-sector/',{sector_id:group.sector_id})"><span>{{group.name}}</span><div><span :style="{width:Math.max(2,Math.min(100,Math.abs(group.return_1m||0)*5))+'%',background:(group.return_1m||0)>=0?'var(--color-up,#f23645)':'var(--color-down,#089981)'}"/></div><strong :class="tone(group.return_1m)">{{percent(group.return_1m)}}</strong></RouterLink><RouterLink class="more" :to="link('sectorandindustry-sector/')">所有板块 <ChevronRight class="inline-block align-middle" :size="18" aria-hidden="true" /></RouterLink></article><article><h3>财报日历</h3><div class="calendar-head"><span>公司</span><span>实际 / 预估</span></div><RouterLink v-for="row in content['stocks-upcoming-earnings'].slice(0,6)" :key="row.href" :to="row.href" class="calendar-row"><span>{{row.name.replace(/^今天 /,'').split(' 实际')[0]}}</span><span>{{row.text.split('实际 ')[1] || '—'}}</span></RouterLink></article><article><h3>最活跃</h3><StockQuoteRows :rows="(movers.active||[]).slice(0,6)"/><RouterLink class="more" :to="link('market-movers-active/')">所有股票 <ChevronRight class="inline-block align-middle" :size="18" aria-hidden="true" /></RouterLink></article><article><h3>市场广度</h3><MarketBreadth :data="breadth"/></article></div>
    </section>
    <section v-if="china" id="stocks" :ref="e=>setElement('stocks',e)"><h2><RouterLink to="/markets/stocks-china/">中国股票 <ChevronRight class="inline-block align-middle" :size="18" aria-hidden="true" /></RouterLink></h2><div class="stock-snapshot"><div><h3>社区趋势</h3><StockQuoteRows :rows="trends" cards/></div><div><h3>市场广度</h3><MarketBreadth :data="breadth"/></div></div><div class="rank-grid"><article v-for="[key,label] in [['active','最高成交量股票'],['volatile','波动最大的股票'],['gainers','股票赢家'],['losers','股票输家']]" :key="key"><h2><RouterLink :to="link('market-movers-active/',{rank:key})">{{label}} <ChevronRight class="inline-block align-middle" :size="18" aria-hidden="true" /></RouterLink></h2><StockQuoteRows :rows="movers[key]||analysis?.rankings?.[key]||[]"/></article></div><h2>财报日历</h2><div class="earnings-cards"><RouterLink v-for="row in content['stocks-upcoming-earnings']" :key="row.href" :to="row.href"><span>{{row.name.replace(/^今天 /,'').split(' 实际')[0]}}</span><small>{{row.text.split('实际 ')[1] || '—'}}</small></RouterLink></div></section>
    <template v-else><section id="trends" :ref="e=>setElement('trends',e)"><h2>社区趋势</h2><StockQuoteRows :rows="trends" cards/></section><section id="movers" :ref="e=>setElement('movers',e)" class="rank-grid"><article v-for="[key,label,metric] in [['unusual','异常成交量','relative_volume'],['volatile','最大波动','volatility'],['gainers','涨幅榜',''],['losers','跌幅榜','']]" :key="key"><h2><RouterLink :to="link('market-movers-active/',{rank:key})">{{label}} <ChevronRight class="inline-block align-middle" :size="18" aria-hidden="true" /></RouterLink></h2><StockQuoteRows :rows="analysis?.rankings?.[key]||movers[key]||[]" :metric="(metric || undefined) as 'relative_volume'|'volatility'|undefined"/></article></section><section id="collections" :ref="e=>setElement('collections',e)"><h2>股票集合</h2><div class="collection-pills"><RouterLink v-for="[rank,label] in collections" :key="rank" :to="link('market-movers-'+rank+'/')">{{label}}</RouterLink></div></section><section id="news" :ref="e=>setElement('news',e)"><h2><RouterLink to="/news/markets/stocks/">新闻 <ChevronRight class="inline-block align-middle" :size="18" aria-hidden="true" /></RouterLink></h2><div class="news-grid"><RouterLink v-for="item in news.slice(0,12)" :key="item.id||item.article_id||item.title" :to="newsLink(item)"><small>{{item.source_name}} <time>{{item.published_at?new Date(item.published_at).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'}):''}}</time></small><strong>{{item.title}}</strong></RouterLink></div><p v-if="!news.length" class="market-empty">暂无新闻</p></section><section id="heatmap" :ref="e=>setElement('heatmap',e)"><h2><RouterLink :to="link('sectorandindustry-sector/')">板块热图 <ChevronRight class="inline-block align-middle" :size="18" aria-hidden="true" /></RouterLink></h2><MarketHeatmap :rows="analysis?.heatmap_members||[]"/></section></template>
    <template v-if="china"><section id="government-bond" :ref="e=>setElement('government-bond',e)"><h2>中国政府债券收益率</h2><RouterLink class="more" to="/yield-curves/">自定义曲线 <ChevronRight class="inline-block align-middle" :size="18" aria-hidden="true" /></RouterLink><div class="table-scroll"><table><thead><tr><th v-for="h in ['商品代码','票息','收益率 %','到期日','价格','1天收益变动','1天价格变动']" :key="h">{{h}}</th></tr></thead><tbody><tr v-for="row in content.bond.rows" :key="row[0]"><td v-for="(cell,i) in row" :key="i"><RouterLink v-if="i===0" :to="`/symbols/TVC-${cell.split(' ')[0]}/`">{{cell}}</RouterLink><template v-else>{{cell}}</template></td></tr></tbody></table></div></section><section id="corporate-bonds" :ref="e=>setElement('corporate-bonds',e)"><h2>中国公司债券</h2><div class="reference-card-grid"><RouterLink v-for="row in content['corporate-bonds-rates-highest-yield']" :key="row.href" :to="row.href"><img v-if="row.logo" :src="row.logo" alt="" loading="lazy"><strong>{{row.name}}</strong><span>{{row.yield}}<small>{{row.maturity}}</small></span></RouterLink></div></section><section id="etfs" :ref="e=>setElement('etfs',e)"><h2>交易型基金</h2><StockQuoteRows v-if="etfs.length" :rows="etfs"/><div v-else class="reference-card-grid"><RouterLink v-for="row in content['country-top-etfs-most-traded']" :key="row.href" :to="row.href"><img v-if="row.logo" :src="row.logo" alt="" loading="lazy"><strong>{{row.name}}</strong><span>{{row.text.replace(row.name,'').trim()}}</span></RouterLink></div></section><section id="economy" :ref="e=>setElement('economy',e)"><h2><RouterLink to="/markets/world-economy/countries/china/">中国经济 <ChevronRight class="inline-block align-middle" :size="18" aria-hidden="true" /></RouterLink></h2><MarketMacroSummary :rows="macro"/><div class="macro-grid"><article v-for="[label,codes] in macroGroups" :key="label"><h2>{{label}}</h2><RouterLink v-for="row in groupRows(codes)" :key="row.code" :to="`/symbols/ECONOMICS-${(macroSymbols[row.code] || row.code)}/`"><span>{{row.name}}<small>{{row.points.at(-1)?.period_label}}</small></span><strong>{{number(row.points.at(-1)?.value)}} <small>{{row.unit}}</small></strong></RouterLink><p v-if="!groupRows(codes).length" class="market-empty">暂无指标</p></article></div></section></template>
    <p v-if="errors.length" class="refresh-status" role="status"><button @click="load()">重试</button></p><SiteFooter/>
  </main>
</template>
<style scoped src="./market-site.css"></style>
