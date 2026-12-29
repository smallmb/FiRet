<script setup lang="ts">
import { computed, defineAsyncComponent } from 'vue'
import { useRoute } from 'vue-router'
import { detailIdentity } from './identity'
import '../../../styles/typography.css'

// 按证券切换实例。同一证券内部切页不重复挂载页头。
const route = useRoute()
const identity = computed(() => detailIdentity(String(route.params.symbol), route.query))
const Stock = defineAsyncComponent(() => import('../../stocks/StockPage.vue'))
const Index = defineAsyncComponent(() => import('./IndexDetail.vue'))
const Other = defineAsyncComponent(() => import('../NativeInstrumentPage.vue'))
</script>
<template>
  <Index v-if="identity.kind === 'index'" :key="identity.symbol" :symbol="identity.symbol"/>
  <Stock v-else-if="identity.kind === 'stock'" :key="identity.symbol" :symbol="identity.symbol"/>
  <Other v-else :key="identity.symbol"/>
</template>
