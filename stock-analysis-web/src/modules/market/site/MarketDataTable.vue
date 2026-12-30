<script setup lang="ts">
import { computed, ref } from 'vue'
import FlashNumber from '../../../components/FlashNumber.vue'
import TableSkeletonRows from '../../../components/ui/TableSkeletonRows.vue'
import { compact, number, percent, stockPath, tone, type StockQuote, type MarketGroup } from './market-site-api'
const props = defineProps<{ stocks?: StockQuote[]; groups?: MarketGroup[]; sectors?: boolean; performance?: boolean; busy?: boolean; market: string }>()
const sort = ref('market_cap'), descending = ref(true)
const periods = [['1w','1周'],['1m','1月'],['3m','3月'],['6m','6月'],['ytd','YTD'],['1y','1年'],['5y','5年'],['10y','10年'],['all','全部时间']]
const currency = computed(() => props.market === 'HKEX' ? 'HKD' : 'CNY')
const headers = computed(() => props.stocks ? [['name','商品代码'],['turnover',`价格 × 成交量 (${currency.value})`],['price',`价格 (${currency.value})`],['change_percent','涨跌 %'],['volume','成交量'],['relative_volume','相对成交量'],['market_cap',`总市值 (${currency.value})`],['pe_ttm','P/E'],['eps_ttm','摊薄每股收益 · TTM'],['eps_growth_ttm_yoy','每股收益增长 · TTM同比'],['dividend_yield_percent','股息收益率 % · TTM'],['sector','板块'],['analyst_rating','分析师评级'],['volatility','日内振幅']] : props.performance ? [['name',props.sectors ? '板块' : '行业'],['change_percent','涨跌 %'],...periods.map(([key,label])=>[`return_${key}`,`表现 % · ${label}`])] : [['name',props.sectors ? '板块' : '行业'],...(!props.sectors ? [['sector_name','所属板块']] : []),['market_cap',`总市值 (${currency.value})`],['dividend_yield_percent','股息收益率 %（指示）'],['change_percent','涨跌 %'],['volume','成交量'],...(props.sectors ? [['industry_count','行业']] : []),['member_count','股票']])
const rows = computed(() => [...(props.stocks || props.groups || [])].sort((a,b) => {
  const av = (a as unknown as Record<string,unknown>)[sort.value], bv = (b as unknown as Record<string,unknown>)[sort.value]
  // 缺值始终置后，不把未知数据视为零。
  if(av == null) return bv == null ? 0 : 1
  if(bv == null) return -1
  const order = typeof av === 'number' && typeof bv === 'number' ? av-bv : String(av).localeCompare(String(bv),'zh-CN')
  return descending.value ? -order : order
}))
function setSort(key: string) { if (sort.value === key) descending.value = !descending.value; else { sort.value = key; descending.value = true } }
function value(row: StockQuote | MarketGroup, key: string) {
  const raw=(row as unknown as Record<string,unknown>)[key]
  if(['name','sector_name','sector','analyst_rating'].includes(key)) return String(raw || '—')
  const n=typeof raw==='number'?raw:null
  if(key==='dividend_yield_percent') return n==null?'—':`${number(n)}%`
  if(key==='change_percent'||key==='volatility'||key==='eps_growth_ttm_yoy'||key.startsWith('return_')) return percent(n)
  if(key==='relative_volume') return n==null?'—':`${number(n)}×`
  if(key==='member_count') return number(n ?? (row as MarketGroup).stock_count)
  return ['volume','turnover','market_cap'].includes(key) ? compact(n) : number(n)
}
function href(row: StockQuote | MarketGroup) { return 'symbol' in row ? stockPath(row.symbol) : {path:'/markets/stocks-china/sectorandindustry-industry/',query:{market:props.market,...(props.sectors?{sector_id:row.sector_id || row.industry_id}:{industry_id:row.industry_id})}} }
</script>
<template>
  <div class="market-table-scroll" tabindex="0" role="region" aria-label="市场行情表格">
    <div v-if="busy && rows.length" class="firet-loading-bar market-table-progress" aria-hidden="true" />
    <table class="hover-table" :aria-busy="busy">
      <thead><tr><th v-for="[key,label] in headers" :key="key" :aria-sort="sort===key?(descending?'descending':'ascending'):'none'"><button @click="setSort(key)">{{label}} <span v-if="sort===key">{{descending?'↓':'↑'}}</span></button></th></tr></thead>
      <tbody :class="{ 'firet-stale-surface': busy && rows.length }">
        <TableSkeletonRows
          v-if="busy && !rows.length"
          :columns="headers.length"
          :rows="10"
          :lead="stocks ? 'ticker' : 'text'"
          label="正在加载行情表格"
        />
        <template v-else-if="rows.length">
          <tr v-for="(row,i) in rows" :key="'symbol' in row?row.symbol:(row.industry_id || row.sector_id || i)"><td v-for="[key] in headers" :key="key" :class="key==='change_percent'||key.startsWith('return_')?tone((row as unknown as Record<string,number>)[key]):''"><RouterLink v-if="key==='name'" :to="href(row)">{{row.name}}<small v-if="'symbol' in row">{{row.code}}</small></RouterLink><RouterLink v-else-if="key==='sector_name' && 'sector_id' in row" :to="{path:'/markets/stocks-china/sectorandindustry-sector/',query:{sector_id:row.sector_id,market}}">{{value(row,key)}}</RouterLink><template v-else-if="key==='price'"><FlashNumber :value="typeof (row as StockQuote).price === 'number' ? (row as StockQuote).price : null" :text="value(row,key)" :identity="'symbol' in row ? row.symbol : ''" /></template><template v-else-if="key==='change_percent'"><FlashNumber :value="typeof (row as StockQuote).change_percent === 'number' ? (row as StockQuote).change_percent : null" :text="value(row,key)" :identity="'symbol' in row ? row.symbol : ''" mode="tint" /></template><template v-else>{{value(row,key)}}</template></td></tr>
        </template>
        <tr v-else><td :colspan="headers.length" class="empty">暂无数据</td></tr>
      </tbody>
    </table>
  </div>
</template>
<style scoped>
.market-table-scroll{position:relative;overflow:auto;max-width:100%;overscroll-behavior-inline:contain}.market-table-progress{position:sticky;top:0;left:0;z-index:3}table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:14px;line-height:18px}th,td{text-align:right;border-bottom:1px solid #787b8628;padding:15px 14px;height:49px;box-sizing:border-box}th{font-weight:400;font-size:12px;height:63px;color:var(--color-text-secondary)}th:first-child,td:first-child{text-align:left;min-width:180px}th button{font:inherit;color:inherit;border:0;background:none;cursor:pointer;padding:0}td a{font-weight:500;color:inherit;text-decoration:none}td a:hover{color:#2962ff}td small{font-size:12px;color:var(--color-text-secondary)}td:first-child small{display:table;margin-top:4px;padding:2px 6px;border-radius:6px;background:var(--control-hover)}
tr:is(:hover,:focus-within) td:first-child small{background:#2962ff;color:#fff}td{font-variant-numeric:tabular-nums}.positive{color:var(--color-up,#f23645)}.negative{color:var(--color-down,#089981)}.empty{text-align:center;height:160px;color:var(--color-text-secondary)}
</style>
