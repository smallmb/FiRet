<script setup lang="ts">
import FlashNumber from '../../../components/FlashNumber.vue'
import { compact, number, percent, stockPath, tone, type StockQuote } from './market-site-api'
defineProps<{ rows: StockQuote[]; metric?: 'volume' | 'turnover' | 'relative_volume' | 'volatility'; cards?: boolean }>()
</script>
<template>
  <div class="quote-rows" :class="{ cards }">
    <RouterLink v-for="row in rows" :key="row.symbol" :to="stockPath(row.symbol)" class="quote-row" :class="{ 'hover-row': !cards }">
      <img v-if="row.logo_url" :src="row.logo_url" alt="" loading="lazy"><span v-else class="quote-logo">{{ row.name.slice(0,1) }}</span>
      <span class="quote-name"><strong>{{ row.name }}</strong><small>{{ row.code || row.symbol.split(':')[1] }}</small></span>
      <span class="quote-value"><FlashNumber :value="row.price" :text="number(row.price)" :identity="row.symbol" /> <small>{{ row.currency }}</small><span :class="tone(row.change_percent)"><FlashNumber :value="row.change_percent" :text="percent(row.change_percent)" :identity="row.symbol" mode="tint" /></span></span>
      <span v-if="metric" class="quote-metric">{{ metric === 'relative_volume' ? row.relative_volume==null?'—':`${number(row.relative_volume)}×` : metric === 'volatility' ? percent(row.volatility) : compact(row[metric]) }}</span>
    </RouterLink>
    <p v-if="!rows.length" class="market-empty">暂无行情</p>
  </div>
</template>
<style scoped>
.quote-rows{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:56px}.quote-row{display:flex;align-items:center;min-width:0;gap:12px;padding:18px 0;border-bottom:1px solid #787b862b;color:inherit;text-decoration:none}.cards .quote-row:hover{background:var(--control-hover)}.quote-row img,.quote-logo{width:40px;height:40px;border-radius:50%;object-fit:contain;flex-shrink:0}.quote-logo{display:grid;place-items:center;background:#787b8622;font-size:20px}.quote-name{display:flex;flex:1;min-width:0;flex-direction:column;gap:5px}.quote-name strong{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:16px;font-weight:600}.quote-name small,.quote-value small{font-size:12px;color:var(--color-text-secondary)}.quote-name small{align-self:flex-start;padding:2px 6px;border-radius:6px;background:var(--control-hover)}
.quote-row:is(:hover,:focus-visible) .quote-name small{background:#2962ff;color:#fff}
.quote-value{text-align:right;font-size:16px;white-space:nowrap;font-variant-numeric:tabular-nums}.quote-value>span{display:block;margin-top:5px;font-size:14px}.quote-metric{min-width:70px;text-align:right;font-size:14px;font-variant-numeric:tabular-nums}.positive{color:var(--color-up,#f23645)}.negative{color:var(--color-down,#089981)}.market-empty{font-size:14px;color:var(--color-text-secondary);padding:32px 0}.cards{display:flex;overflow:auto;gap:16px;scroll-snap-type:x mandatory}.cards .quote-row{min-width:240px;border:1px solid #787b8640;border-radius:12px;padding:20px;scroll-snap-align:start}@media(max-width:767px){.quote-rows:not(.cards){grid-template-columns:1fr}.quote-metric{min-width:56px}.quote-name strong{font-size:14px}}
</style>
