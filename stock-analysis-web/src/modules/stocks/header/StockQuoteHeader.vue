<script setup lang="ts">

import {computed,ref,watch} from 'vue'
import FlashNumber from '../../../components/FlashNumber.vue'
import type {StockHeaderPayload} from './header-api'
import {headerTime} from './header-model'
import StockHeaderProducts from './StockHeaderProducts.vue'
const props=defineProps<{symbol:string;payload?:StockHeaderPayload;busy:boolean;error:string}>()
const failedLogo=ref(false),profile=computed(()=>props.payload?.data.profile),quote=computed(()=>props.payload?.data.quote)
const market=computed(()=>profile.value?.market||props.symbol.split(':')[0]||'')
const amount=(value:number|null|undefined)=>value==null||!Number.isFinite(value)?'—':value.toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2})
const signed=(value:number|null|undefined)=>value==null?'—':(value>0?'+':'')+amount(value)
const status=computed(()=>quote.value?.market_status||'unknown')
const statusText=computed(()=>({open:'开市',break:'午间休市',closed:'休市',unknown:'交易状态未知'})[status.value])
const stateLabel=computed(()=>({open:'Market open',break:'Break',closed:'Closed',unknown:'—'})[status.value])
const quoteTime=computed(()=>headerTime(quote.value?.as_of||props.payload?.as_of)+(status.value==='closed'&&(quote.value?.as_of||props.payload?.as_of)?'收盘':''))
const statusTitle=computed(()=>statusText.value+(quote.value?.next_open_at?' · 下次开市 '+new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false}).format(new Date(quote.value.next_open_at)):''))
watch(()=>props.symbol,()=>failedLogo.value=false)
</script>
<template><section class="stock-header-identity" :aria-busy="busy"><div class="stock-header-logo"><img v-if="profile?.logo_url&&!failedLogo" :src="profile.logo_url" :alt="profile.name" @error="failedLogo=true"/><span v-else aria-hidden="true">{{profile?.name?.slice(0,1)||'—'}}</span></div><div class="stock-header-details"><h1>{{profile?.name||symbol.split(':')[1]}}</h1><div class="stock-header-listing"><StockHeaderProducts :symbol="symbol" :market="market" :exchange="profile?.exchange||market" :currency="profile?.currency||(market==='HKEX'?'HKD':'CNY')"/><span :data-cursor-hint="statusTitle" :aria-description="statusTitle" class="stock-header-status" :class="{'is-open':status==='open'}" tabindex="0"><span aria-hidden="true">━</span> {{stateLabel}}</span><span :data-cursor-hint="`行情固定延迟 ${quote?.delay_minutes??payload?.delay_minutes??15} 分钟`" :aria-description="`行情固定延迟 ${quote?.delay_minutes??payload?.delay_minutes??15} 分钟`" class="stock-header-delay" tabindex="0">{{quote?.delay_minutes??payload?.delay_minutes??15}} min delayed</span></div><div class="stock-header-quote"><strong><FlashNumber :value="quote?.price" :text="amount(quote?.price)" :identity="symbol" /></strong><span class="stock-header-currency">{{profile?.currency||(market==='HKEX'?'HKD':'CNY')}}</span><span class="stock-header-change" :class="{'is-up':(quote?.change_percent??0)>0,'is-down':(quote?.change_percent??0)<0}"><span><FlashNumber :value="quote?.change" :text="signed(quote?.change)" :identity="symbol" mode="tint" /></span><span><FlashNumber :value="quote?.change_percent" :text="signed(quote?.change_percent)+(quote?.change_percent!=null?'%':'')" :identity="symbol" mode="tint" /></span></span></div><div class="stock-header-time">{{quoteTime||'—'}}</div><p v-if="error" class="stock-header-error" role="alert">{{error}}</p></div></section></template>
