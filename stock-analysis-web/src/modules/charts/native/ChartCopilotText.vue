<script setup lang="ts">
import { computed } from 'vue'
import { useAuiState } from '@assistant-ui/vue'
import DOMPurify from 'dompurify'
import { marked } from 'marked'

// 将流式文本渲染为经过净化的 Markdown。
const part = useAuiState(state => state.part)
const html = computed(() => part.value.type === 'text'
  ? DOMPurify.sanitize(marked.parse(part.value.text, { async: false })) : '')
</script>

<template><div class="markdown" v-html="html" /></template>

<style scoped>
.markdown { overflow-wrap: anywhere; line-height: 1.65; }
.markdown :deep(p) { margin: 0 0 10px; }
.markdown :deep(p:last-child) { margin-bottom: 0; }
.markdown :deep(ul), .markdown :deep(ol) { padding-left: 20px; margin: 8px 0; }
.markdown :deep(h1), .markdown :deep(h2), .markdown :deep(h3) { font-size: 15px; font-weight: 650; margin: 12px 0 6px; }
.markdown :deep(pre) { overflow: auto; padding: 10px; border-radius: 8px; background: #787b861c; }
.markdown :deep(code) { background: #787b861c; border-radius: 4px; }
.markdown :deep(table) { border-collapse: collapse; display: block; overflow: auto; }
.markdown :deep(td), .markdown :deep(th) { border: 1px solid #787b8640; padding: 5px 8px; }
.markdown :deep(a) { color: #2962ff; text-decoration: underline; }
</style>
