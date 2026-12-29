<script lang="ts">
import { getScreenerLogo } from '../screener-api'

// 旧接口未携带图标字段时，新闻、同行与成分股共享查询，短期缓存缺图结果。
const lookups = new Map<string, { until: number; result: Promise<string | undefined> }>()
function lookup(symbol: string) {
  const cached = lookups.get(symbol)
  if (cached && cached.until > Date.now()) return cached.result
  const result = getScreenerLogo(symbol).then(({ data }) => {
    const url = data?.logo_url
    return url?.startsWith('/api/v1/market/logos/') ? url : undefined
  })
  if (lookups.size >= 512) lookups.delete(lookups.keys().next().value!)
  lookups.set(symbol, { until: Date.now() + 300_000, result })
  return result
}
</script>

<script setup lang="ts">
import { computed, ref, watchEffect, type ComponentPublicInstance } from 'vue'
import { AvatarRoot, AvatarImage, AvatarFallback } from 'reka-ui'

const props = defineProps<{ symbol: string; name: string; src?: string | null }>()
const root = ref<ComponentPublicInstance>()
const resolved = ref<string>()
const imageUrl = computed(() => props.src === undefined ? resolved.value : props.src)

// 新接口明确返回 null 时直接显示首字。只有旧接口的可见股票才按需查询。
watchEffect(cleanup => {
  const symbol = props.symbol
  resolved.value = undefined
  if (props.src !== undefined || !root.value || !/^(SSE:6\d{5}|SZSE:[03]\d{5}|BSE:\d{6}|HKEX:\d{1,5})$/.test(symbol)) return
  let active = true
  const observer = new IntersectionObserver(([entry]) => {
    if (!active || !entry?.isIntersecting) return
    observer.disconnect()
    void lookup(symbol).then(url => { if (active) resolved.value = url })
  })
  observer.observe(root.value.$el)
  cleanup(() => { active = false; observer.disconnect() })
}, { flush: 'post' })
</script>

<template>
  <AvatarRoot ref="root" class="shrink-0 overflow-hidden rounded-full">
    <AvatarImage v-if="imageUrl" :src="imageUrl" class="size-full object-contain" alt=""/>
    <AvatarFallback aria-hidden="true">{{ name?.replace(/^[*＊]/, '')[0] || symbol.split(':')[1]?.[0] }}</AvatarFallback>
  </AvatarRoot>
</template>
