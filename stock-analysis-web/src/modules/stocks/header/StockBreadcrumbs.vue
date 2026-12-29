<script setup lang="ts">
import type { StockProfile } from '../types'
import { classificationLink } from './header-model'
defineProps<{profile?:StockProfile;slug:string}>()
</script>
<template>
  <!-- 分类与上市地均取当前股票资料，不保留比亚迪样例文字。 -->
  <nav class="stock-header-breadcrumbs" aria-label="证券面包屑"><RouterLink to="/markets/">市场</RouterLink><span>/</span><RouterLink :to="(profile?.market||slug.split('-')[0])==='HKEX'?'/markets/china/?market=HKEX':'/markets/china/'">{{(profile?.market||slug.split('-')[0])==='HKEX'?'中国香港':'中国'}}</RouterLink><span>/</span><RouterLink :to="(profile?.market||slug.split('-')[0])==='HKEX'?'/markets/stocks-china/?market=HKEX':'/markets/stocks-china/'">股票</RouterLink><span>/</span><RouterLink v-if="profile?.sector" :to="classificationLink('sector',profile.sector,profile.industry,profile.market)!">{{profile.sector}}</RouterLink><span v-else>—</span><span>/</span><RouterLink v-if="profile?.sector&&profile.industry" :to="classificationLink('industry',profile.sector,profile.industry,profile.market)!">{{profile.industry}}</RouterLink><span v-else>{{profile?.industry||'—'}}</span><span>/</span><RouterLink :to="`/symbols/${slug}/`">{{profile?.code||slug.split('-')[1]}}</RouterLink></nav>
</template>
