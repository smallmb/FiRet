<script setup lang="ts">
import { ChevronRight } from '@lucide/vue'
import type { RouteLocationRaw } from 'vue-router'

// 层级与字号独立，标题链接支持键盘导航。
defineProps<{ title: string; to?: RouteLocationRaw; small?: boolean }>()
</script>
<template>
  <component :is="small ? 'h3' : 'h2'" class="font-semibold leading-tight tracking-tight"
    :class="small ? 'text-xl md:text-[28px]' : 'text-[28px] md:text-[36px]'">
    <RouterLink v-if="to" :to="to" class="inline-flex items-center hover:opacity-75">
      {{ title }}<ChevronRight class="size-[0.8em]" :stroke-width="3" aria-hidden="true" />
    </RouterLink>
    <template v-else>{{ title }}</template>
  </component>
</template>
