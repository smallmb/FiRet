<script setup lang="ts">
import { computed } from 'vue'
import { CollapsibleRoot, CollapsibleTrigger, CollapsibleContent } from 'reka-ui'
import SectionLink from '../../components/ui/SectionLink.vue'
import DetailFacts from '../instruments/detail/DetailFacts.vue'
import StockNews from './StockNews.vue'
import StockTechnicals from './StockTechnicals.vue'
import StockEmployees from './StockEmployees.vue'
import StockForecast from './StockForecast.vue'
import StockFinancialOverview from './StockFinancialOverview.vue'
import type { StockPageBundle } from './stock-page-api'
import { stockAmount, stockNumber, stockFacts } from './stock-page-model'

const props=defineProps<{symbol:string;title:string;bundle:StockPageBundle}>()
const profile=computed(()=>props.bundle.fundamentals.profile)
const latest=computed(()=>props.bundle.reports[0]?.report)
const link=(tab:string)=>'/symbols/'+props.symbol.replace(':','-')+(tab?'/'+tab:'')
const company=computed<[string,string][]>(()=>{
  const {sector,industry}=props.bundle.detail.profile
  const info=profile.value
  return [['板块',sector],['行业',industry],['首席执行官',info?.ceo],['总部',info?.headquarters],
    ['成立日期',info?.founded_on],['上市日期',props.bundle.listing],['公司全称',info?.legal_name],['英文名称',info?.english_name]]
    .map(([label,value])=>[label!,value||'—'] as [string,string])
})
const site=computed(()=>{
  const raw=profile.value?.website?.trim()
  if(!raw)return
  try{
    const url=new URL(/^https?:/i.test(raw)?raw:'https://'+raw)
    if(['http:','https:'].includes(url.protocol))return url
  }catch{ /* 资料中的无效网址不生成链接。 */ }
})

</script>
<template>
  <div class="grid min-w-0 grid-cols-1 gap-14 text-subtle md:gap-20">
    <section>
      <SectionLink small title="关键统计数据" :to="link('financials-statistics-and-ratios')"/>
      <DetailFacts :rows="stockFacts(bundle).slice(0,8)"/>
    </section>
    <section>
      <SectionLink small title="最近披露" :to="link('documents')"/>
      <DetailFacts :rows="[['最近报告期',latest?.report_period||'—'],['披露日期',latest?.disclosure_date||'—'],
        ['基本每股收益',stockNumber(bundle.reports[0]?.metrics.eps_basic?.value)],['营业收入',stockAmount(bundle.reports[0]?.metrics.revenue?.value)]]"/>
    </section>
    <StockEmployees :symbol="symbol" :bundle="bundle"/>
    <section>
      <SectionLink small title="公司信息"/>
      <DetailFacts :rows="company"/>
      <a v-if="site" :href="site.href" class="mt-5 inline-block text-focus" target="_blank" rel="noopener noreferrer">{{ site.hostname }} ↗</a>
      <CollapsibleRoot v-if="profile?.description" v-slot="{open}" class="mt-5 max-w-5xl text-base leading-7">
        <p v-if="!open" class="line-clamp-3">{{ profile.description }}</p>
        <CollapsibleContent>{{ profile.description }}</CollapsibleContent>
        <CollapsibleTrigger class="border-0 bg-transparent p-0 font-sans text-base text-focus">{{ open?'收起':'阅读更多' }}</CollapsibleTrigger>
      </CollapsibleRoot>
    </section>
    <StockFinancialOverview :symbol="symbol" :bundle="bundle"/>
    <StockNews :symbol="symbol" compact/>
    <div class="grid min-w-0 gap-10 lg:grid-cols-2">
      <StockTechnicals :symbol="symbol" compact/>
      <StockForecast :symbol="symbol" compact/>
    </div>
    <section>
      <SectionLink small title="季节性" :to="link('seasonals')"/>
      <slot name="seasonals"/>
    </section>
  </div>
</template>
