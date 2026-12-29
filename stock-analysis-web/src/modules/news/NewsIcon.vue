<script setup lang="ts">
import { ChevronDown, ChevronUp, Plus, ChevronLeft, Link, X } from '@lucide/vue'

// 保持新闻工具栏原有名称和尺寸，统一使用组件库图标。
const icons = { down:ChevronDown, up:ChevronUp, plus:Plus, back:ChevronLeft, link:Link, close:X }
withDefaults(defineProps<{ name:keyof typeof icons; size?:number }>(), {size:20})
</script>
<template>
  <component :is="icons[name]" :size="size" :stroke-width="1.6" aria-hidden="true" />
</template>
