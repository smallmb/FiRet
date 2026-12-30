<script setup lang="ts">
import { isDomesticNewsSymbol, safeNewsUrl, type ArticleSegment } from './reader-model'
defineProps<{ segments: ArticleSegment[]; symbols: { code: string; name: string }[] }>()
defineEmits<{ symbol: [code: string] }>()
</script>
<template>
  <!-- 正文片段按原始强调和链接显示，禁止把来源文本作为 HTML 执行。 -->
  <template v-for="(segment, index) in segments" :key="index"><span v-if="segment.symbol && !isDomesticNewsSymbol(segment.symbol)">{{ symbols.find(s => s.code === segment.symbol)?.name || segment.symbol }}</span><button v-else-if="segment.symbol" class="article-inline-symbol" @click="$emit('symbol', segment.symbol)">{{ symbols.find(s => s.code === segment.symbol)?.name || segment.symbol }}</button><component :is="safeNewsUrl(segment.href) ? 'a' : 'span'" v-else :href="safeNewsUrl(segment.href)" :target="segment.href ? '_blank' : undefined" :rel="segment.href ? 'noopener noreferrer' : undefined" :style="{ fontWeight: segment.bold ? 600 : undefined, fontStyle: segment.italic ? 'italic' : undefined }">{{ segment.text }}</component></template>
</template>
<style scoped>
a{color:#2962ff;text-decoration:none}.article-inline-symbol{display:inline;padding:2px 6px;border:0;border-radius:4px;background:color-mix(in srgb,currentColor 8%,transparent);color:inherit;font:inherit;font-size:14px;line-height:20px;font-weight:500;cursor:pointer}
</style>
