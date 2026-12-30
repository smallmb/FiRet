<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { ChevronRight, Newspaper } from '@lucide/vue'
import SiteFooter from '../../../layout/SiteFooter.vue'
import OverviewHeader from './OverviewHeader.vue'
import MarketPriceChart from './MarketPriceChart.vue'
import MarketHeatmap from './MarketHeatmap.vue'
import OverviewCalendar from './OverviewCalendar.vue'
import CommunityTrends from '../region/CommunityTrends.vue'
import BreadthGauge from '../region/BreadthGauge.vue'
import QueryBlock from '../region/QueryBlock.vue'
import StockIdentity from '../region/StockIdentity.vue'
import StockPrice from '../region/StockPrice.vue'
import { breadthGroups } from '../region/breadth-model'
import { snapshotLabel, type Region } from '../region/api'
import { newsDate } from '../../news/reader-model'
import StockAvatar from '../region/StockAvatar.vue'
import { RANK_TITLES } from '../screener'
import { percent, stockPath } from './market-site-api'
import { useStockOverview } from './useStockOverview'
import { rankings, monthlyLeaders, rankPath, sectorPath } from './overview-model'

const route = useRoute()
const market = computed<Region>(() => route.query.market === 'HKEX' ? 'HKEX' : 'CN')
const { store, sectors, busy } = useStockOverview(market)
const leaders = computed(() => monthlyLeaders(sectors.value))
const scale = computed(() => Math.max(.01,...leaders.value.map(row => Math.abs(row.return_1m!))))
// 空结果不占据大卡片，失败时仍展示重试入口，加载期间预留位置。
const hasSectors = computed(() => !store.analysis.data || !!sectors.value.length)
const hasLeaders = computed(() => !store.analysis.data || !!leaders.value.length)
const hasReports = computed(() => store.calendar.data == null || !!store.calendar.data.length)
const delayed = computed(() => store.analysis.data?.snapshot_mode === 'intraday_delayed')
const activePath = computed(() => rankPath(market.value,'active'))
const newsPath = computed(() => market.value === 'CN' ? '/news/markets/stocks/' : '/news-flow/?country=hk')
// 广度分母和取整规则复用市场页，只显示涨跌和两百日均线两组。
const gauges = computed(() => {
  if (!store.breadth.data) return []
  return breadthGroups(store.breadth.data).filter(g => ['advance','average'].includes(g.kind))
    .map(g => g.kind === 'average' ? {...g,title:'高于移动平均线，200日',options:g.options.slice(-1)} : g)
})
// 现有接口缺少现金与员工人数，不提供无法计算的筛选预设。
const collections = computed(() => Object.entries(RANK_TITLES)
  .filter(([key]) => market.value === 'CN' ? !key.includes('employ') && key !== 'highest-cash'
    : key === 'active' || rankings.some(row => row[2] === key)))
</script>
<template>
  <main :key="market" class="region-view page-document stock-overview" data-vue-page="market-overview" :aria-busy="busy">
    <OverviewHeader :market="market"/>
    <section id="summary">
      <h2>市场摘要</h2>
      <div class="summary-grid" :class="{ 'no-leaders':!hasLeaders, 'no-reports':!hasReports }">
        <article class="panel benchmark">
          <QueryBlock :market="market" :query="store.index" v-slot="{data}">
            <MarketPriceChart v-if="data[0]" :key="data[0].symbol" :quote="data[0]"/>
          </QueryBlock>
        </article>
        <article v-if="hasLeaders" class="panel">
          <h3>板块表现，1个月</h3>
          <QueryBlock :market="market" :query="store.analysis">
            <div v-for="group in leaders" :key="group.name" class="bar-row hover-row">
              <RouterLink v-if="group.sector_id" :to="sectorPath(group.sector_id)">{{ group.name }}</RouterLink>
              <span v-else>{{ group.name }}</span>
              <span :class="{'gain':group.return_1m!>0,'loss':group.return_1m!<0}">{{ percent(group.return_1m) }}</span>
              <div class="track"><i :class="group.return_1m!<0?'loss':'gain'" :style="{width:Math.abs(group.return_1m!)/scale*50+'%'}"/></div>
            </div>
            <p v-if="store.directory.error" role="status">板块目录加载失败，暂时仅展示行情。<button @click="store.directory.refresh(market)">重试</button></p>
          </QueryBlock>
          <RouterLink v-if="market==='CN'" class="more" :to="sectorPath()">查看所有板块<ChevronRight/></RouterLink>
        </article>
        <article v-if="hasReports" class="panel">
          <h3>财报日历</h3>
          <QueryBlock :query="store.calendar" :market="market" v-slot="{data}"><OverviewCalendar :rows="data" reports/></QueryBlock>
        </article>
        <article class="panel most-active">
          <h3><RouterLink :to="activePath">最活跃</RouterLink></h3>
          <QueryBlock :query="store.analysis" :market="market" v-slot="{data}">
            <div class="labels" :data-cursor-hint="snapshotLabel(data)"><span>商品</span><span>价格</span></div>
            <RouterLink v-for="row in data.rankings.active" :key="row.symbol" class="quote active hover-row group" :to="stockPath(row.symbol)">
              <StockIdentity :row="row" :delayed="delayed"/><StockPrice :row="row" class="amount"/>
            </RouterLink>
            <p v-if="!data.rankings.active?.length">暂无活跃交易数据</p>
          </QueryBlock>
          <RouterLink :to="activePath" class="more">查看所有活跃交易股票<ChevronRight/></RouterLink>
        </article>
        <article class="panel">
          <h3>市场广度</h3>
          <QueryBlock :query="store.breadth" :market="market" v-slot="{data}">
            <BreadthGauge v-for="g in gauges" :key="g.kind" v-bind="g" :data="data"/>
          </QueryBlock>
          <RouterLink class="more" :to="rankPath(market,'all-stocks')">{{ market==='CN'?'查看全部中国股票':'查看香港活跃股票' }}<ChevronRight/></RouterLink>
        </article>
      </div>
    </section>
    <section id="trends">
      <h2>社区趋势</h2>
      <QueryBlock :query="store.trends" :market="market" v-slot="{data}"><CommunityTrends :rows="data"/></QueryBlock>
    </section>
    <section id="movers">
      <QueryBlock :market="market" :query="store.analysis" v-slot="{data}">
        <div class="rank-grid">
          <article v-for="([key,label,rank,more],i) in rankings" :key="key">
            <h2><RouterLink :to="rankPath(market,rank)">{{ label }}<ChevronRight/></RouterLink></h2>
            <div class="ranks" :class="{paired:i<2}">
              <RouterLink v-for="row in data.rankings[key]" :key="row.symbol" class="quote hover-row group" :to="stockPath(row.symbol)" :data-cursor-hint="snapshotLabel(data)">
                <StockIdentity :row="row" :delayed="delayed"/><StockPrice :row="row" class="amount" :badge="i>=2"/>
              </RouterLink>
            </div>
            <p v-if="!data.rankings[key]?.length">暂无排名数据</p>
            <RouterLink :to="rankPath(market,rank)" class="more">{{ more }}<ChevronRight/></RouterLink>
          </article>
        </div>
      </QueryBlock>
    </section>
    <section id="collections">
      <h2>股票集合</h2>
      <nav aria-label="股票集合">
        <RouterLink v-for="[rank,label] in collections" :key="rank" :to="rankPath(market,rank)">{{ rank==='all-stocks'?'所有股票':label }}</RouterLink>
      </nav>
    </section>
    <section id="news">
      <h2><RouterLink :to="newsPath">新闻<ChevronRight/></RouterLink></h2>
      <QueryBlock :market="market" :query="store.news" v-slot="{data}">
        <div class="news-grid">
          <RouterLink class="hover-row" v-for="item in data" :key="item.id" :to="{path:'/news-flow/', query:{article:item.id}}">
            <span>
              <StockAvatar v-if="item.symbols[0]" :symbol="item.symbols[0].code" :name="item.symbols[0].name" :src="item.symbols[0].logo_url" class="publisher-logo"/>
              <Newspaper v-else :size="16"/>
              <time :datetime="item.published_at || undefined">{{ newsDate(item.published_at,false,item.publication_precision==='date') }}</time> · {{ item.publisher }}
            </span>
            <strong>{{ item.title }}</strong>
          </RouterLink>
        </div>
        <RouterLink :to="newsPath" class="more">继续阅读<ChevronRight/></RouterLink>
      </QueryBlock>
    </section>
    <section id="ipo">
      <h2>IPO日历</h2>
      <QueryBlock :market="market" :query="store.listings" v-slot="{data}"><OverviewCalendar :rows="data"/></QueryBlock>
    </section>
    <section v-if="hasSectors" id="heatmap">
      <h2><RouterLink v-if="market==='CN'" :to="sectorPath()">板块热图<ChevronRight/></RouterLink><template v-else>板块热图</template></h2>
      <QueryBlock :market="market" :query="store.analysis"><MarketHeatmap :rows="sectors"/></QueryBlock>
      <RouterLink v-if="market==='CN'" class="more" :to="sectorPath()">查看所有板块<ChevronRight/></RouterLink>
    </section>
  </main>
  <SiteFooter/>
</template>
<style scoped src="./market-site.css"></style>
