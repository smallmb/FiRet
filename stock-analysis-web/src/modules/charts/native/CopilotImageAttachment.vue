<script setup lang="ts">
import { ref, watch } from 'vue'
import { AttachmentPrimitiveName, useAuiState } from '@assistant-ui/vue'
import { DialogClose, DialogContent, DialogOverlay, DialogPortal, DialogRoot, DialogTitle, DialogTrigger } from 'reka-ui'
import { Image as ImageIcon, X } from '@lucide/vue'
import { embeddedImageSource } from './copilot-attachment-preview'

const attachment = useAuiState(state => state.attachment)
const src = ref<string>()
const failed = ref(false)

// 按 assistant-ui 的图片预览方式创建并释放本地对象地址。
watch([() => attachment.value.file, () => embeddedImageSource(attachment.value)], ([file, embedded], _old, cleanup) => {
  failed.value = false
  src.value = file ? URL.createObjectURL(file) : embedded
  if (file && src.value) {
    const url = src.value
    cleanup(() => URL.revokeObjectURL(url))
  }
}, { immediate: true })
</script>

<template>
  <DialogRoot>
    <DialogTrigger as-child>
      <button type="button" class="image-preview" :aria-label="`预览图片 ${attachment.name}`" @click.stop>
        <img v-if="src && !failed" :src="src" :alt="attachment.name" @error="failed = true" />
        <span v-else class="image-fallback"><ImageIcon :size="20" /></span>
        <span class="image-name"><AttachmentPrimitiveName /></span>
      </button>
    </DialogTrigger>
    <DialogPortal>
      <DialogOverlay class="image-dialog-overlay" />
      <DialogContent class="image-dialog" :aria-describedby="undefined">
        <div class="image-dialog-header">
          <DialogTitle class="image-dialog-title"><AttachmentPrimitiveName /></DialogTitle>
          <DialogClose class="image-dialog-close" aria-label="关闭图片预览"><X :size="18" /></DialogClose>
        </div>
        <img v-if="src && !failed" class="image-full" :src="src" :alt="attachment.name" @error="failed = true" />
        <p v-else class="image-error">图片预览不可用</p>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>

<style scoped>
.image-preview { position: relative; display: block; overflow: hidden; width: 100px; height: 72px; padding: 0; border: 0; border-radius: 11px; background: var(--ai-surface); color: var(--ai-text); cursor: pointer; }
.image-preview:focus-visible { outline: 2px solid var(--ai-accent); outline-offset: -2px; }
.image-preview img, .image-fallback { width: 100%; height: 100%; object-fit: cover; }
.image-fallback { display: grid; place-items: center; }
.image-name { position: absolute; inset: auto 0 0; overflow: hidden; padding: 9px 5px 4px; color: white; background: linear-gradient(transparent, #000a); font-size: 10px; text-overflow: ellipsis; white-space: nowrap; text-align: left; }
.image-dialog-overlay { position: fixed; z-index: 2201; inset: 0; background: #0009; }
.image-dialog { position: fixed; z-index: 2202; top: 50%; left: 50%; transform: translate(-50%, -50%); box-sizing: border-box; width: max-content; max-width: 92vw; padding: 12px; border: 1px solid var(--color-border, #787b8650); border-radius: 14px; background: var(--color-bg-primary, #222); color: var(--color-text-primary, #fff); box-shadow: 0 12px 36px #0005; }
.image-dialog-header { display: flex; align-items: center; gap: 16px; justify-content: space-between; margin-bottom: 8px; }
.image-dialog-title { overflow: hidden; max-width: 70vw; text-overflow: ellipsis; white-space: nowrap; font-size: 14px; font-weight: 600; }
.image-dialog-close { display: grid; place-items: center; padding: 5px; border: 0; border-radius: 50%; background: transparent; color: inherit; cursor: pointer; }
.image-full { display: block; max-width: 88vw; max-height: 78vh; object-fit: contain; border-radius: 6px; }
.image-error { font-size: 13px; }
</style>
