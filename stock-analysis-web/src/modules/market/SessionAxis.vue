<script setup lang="ts">
import { computed } from 'vue'

// 首条行情到达前显示交易时钟，不构造任何价格或成交量。
const props = defineProps<{ hongKong:boolean }>()
const labels = computed(() => props.hongKong
  ? ['09:30','10:00','10:30','11:00','11:30','12:00','13:30','14:00','14:30','15:00','15:30','16:00']
  : ['09:30','10:00','10:30','11:00','11:30','13:30','14:00','14:30','15:00'])
</script>
<template>
  <div class="pointer-events-none absolute inset-x-0 bottom-0 z-[2] flex justify-between pb-1 text-xs font-medium tabular-nums text-subtle sm:pr-[68px]"
    aria-label="交易时间（北京时间）" data-session-axis>
    <span v-for="(label,i) in labels" :key="label" :class="{'hidden sm:block':i%2 && i!==labels.length-1}">{{ label }}</span>
  </div>
</template>
