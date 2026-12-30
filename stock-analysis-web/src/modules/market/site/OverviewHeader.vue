<script setup lang="ts">
import type { Region } from '../region/api'
import StockSectionHeader from './StockSectionHeader.vue'

defineProps<{ market: Region }>()
</script>
<template>
  <StockSectionHeader :market="market" section="overview" />
</template>
