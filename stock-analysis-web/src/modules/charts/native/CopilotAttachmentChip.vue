<script setup lang="ts">
import { computed } from 'vue'
import { AttachmentPrimitiveName, AttachmentPrimitiveRemove, AttachmentPrimitiveRoot, useAui, useAuiState } from '@assistant-ui/vue'
import { Check, FileText, X } from '@lucide/vue'
import CopilotImageAttachment from './CopilotImageAttachment.vue'
import { isImageAttachment } from './copilot-attachment-preview'

withDefaults(defineProps<{ removable?: boolean }>(), { removable: true })

// 每个附件读取自己的 SDK 状态，进度对应本地文件读取。
const status = useAuiState(state => state.attachment.status)
const image = useAuiState(state => isImageAttachment(state.attachment))
const attachment = useAuiState(state => state.attachment)
const aui = useAui()
const progress = computed(() => status.value.type === 'running' ? status.value.progress : 100)
const ready = computed(() => status.value.type === 'requires-action' || status.value.type === 'complete')

// 使用独立的视觉副本播放收起效果，附件本身立即从 SDK 中移除。
function animateAttachmentRemoval(chip: HTMLElement, file?: File): (() => void) | undefined {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches || !chip.animate) return
  const box = chip.closest('.composer-box')?.getBoundingClientRect()
  if (!box) return
  const rect = chip.getBoundingClientRect()
  const ghost = chip.cloneNode(true) as HTMLElement
  ghost.classList.remove('ready')
  ghost.classList.add('attachment-removal-ghost')
  ghost.querySelectorAll('.remove, .progress-text').forEach(node => node.remove())
  ghost.setAttribute('aria-hidden', 'true')
  ghost.inert = true
  Object.assign(ghost.style, { position: 'fixed', left: `${rect.left}px`, top: `${rect.top}px`,
    width: `${rect.width}px`, height: `${rect.height}px`, margin: '0', pointerEvents: 'none', zIndex: '2200', animation: 'none' })
  // 副本挂到页面根节点后仍使用输入区的主题颜色。
  const colors = getComputedStyle(chip)
  for (const name of ['--ai-bg', '--ai-text', '--ai-muted', '--ai-accent', '--ai-surface', '--ai-border', '--ai-hover']) {
    ghost.style.setProperty(name, colors.getPropertyValue(name))
  }
  const preview = ghost.querySelector('img')
  const url = file && preview ? URL.createObjectURL(file) : undefined
  if (url && preview) preview.src = url
  document.body.appendChild(ghost)
  const x = box.left + 18 - (rect.left + rect.width / 2)
  const y = box.bottom - 16 - (rect.top + rect.height / 2)
  const animation = ghost.animate([
    { transform: 'translate(0, 0) scale(1)', opacity: 1, offset: 0 },
    { transform: 'translate(0, -3px) scale(1.04)', opacity: 1, offset: .18 },
    { transform: `translate(${x}px, ${y}px) scale(.22)`, opacity: 0, offset: 1 },
  ], { duration: 300, easing: 'cubic-bezier(.4, 0, .2, 1)', fill: 'forwards' })
  const cleanup = () => { ghost.remove(); if (url) URL.revokeObjectURL(url) }
  void animation.finished.then(cleanup, cleanup)
  return () => { animation.cancel(); cleanup() }
}

async function removeAttachment(event: MouseEvent) {
  const chip = (event.currentTarget as HTMLElement).closest<HTMLElement>('.attachment-chip')
  const cancel = chip ? animateAttachmentRemoval(chip, attachment.value.file) : undefined
  try { await aui.attachment.remove() } catch { cancel?.() }
}
</script>

<template>
  <AttachmentPrimitiveRoot class="attachment-chip" :class="{ ready: ready && removable, image, failed: status.type === 'incomplete' }"
    :style="{ '--progress': progress / 100 }">
    <CopilotImageAttachment v-if="image" />
    <template v-else>
      <span class="chip-fill" aria-hidden="true" />
      <span class="chip-icon" aria-hidden="true">
        <Check v-if="ready && removable" class="check" :size="15" />
        <FileText v-else :size="15" />
      </span>
      <span class="chip-name"><AttachmentPrimitiveName /></span>
    </template>
    <span v-if="status.type === 'running'" class="progress-text" role="progressbar" aria-label="正在准备附件"
      :aria-valuenow="progress" aria-valuemin="0" aria-valuemax="100">{{ progress }}%</span>
    <AttachmentPrimitiveRemove v-if="removable" class="remove" :aria-label="`移除附件 ${attachment.name}`"
      @click.prevent.stop="removeAttachment"><X :size="14" /></AttachmentPrimitiveRemove>
  </AttachmentPrimitiveRoot>
</template>

<style scoped>
.attachment-chip { position: relative; isolation: isolate; display: inline-flex; align-items: center; gap: 6px; overflow: hidden; max-width: 100%; margin-bottom: 6px; padding: 4px 6px 4px 4px; border: 1px solid var(--ai-border); border-radius: 999px; background: var(--ai-surface); color: var(--ai-text); font-size: 12px; }
.chip-fill { position: absolute; z-index: -1; inset: 0; background: color-mix(in srgb, #249b66 28%, var(--ai-bg)); transform: scaleX(var(--progress)); transform-origin: left; transition: transform .18s ease; }
.chip-icon { position: relative; display: grid; place-items: center; flex: none; width: 24px; height: 24px; border-radius: 50%; background: var(--ai-hover); }
.chip-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.progress-text { flex: none; font-size: 10px; font-variant-numeric: tabular-nums; }
.remove { display: grid; place-items: center; flex: none; padding: 3px; border: 0; border-radius: 50%; background: transparent; color: inherit; cursor: pointer; }
.remove:hover { background: var(--ai-hover); }
.attachment-chip.image { overflow: visible; gap: 0; padding: 0; border: 0; border-radius: 11px; background: transparent; }
.image .remove { position: absolute; z-index: 1; top: 3px; right: 3px; width: 23px; height: 23px; padding: 0; border: 1px solid #ffffff80; background: #20242cdb; color: white; }
.image .remove:hover { background: #111827; }
.remove:focus-visible { outline: 2px solid var(--ai-accent); outline-offset: 2px; }
.image .progress-text { position: absolute; top: 4px; left: 4px; padding: 2px 4px; border-radius: 5px; background: #0009; color: white; }
.ready { animation: ready-pill .85s ease-out; }
.ready .chip-fill { opacity: 0; }
.ready .chip-icon { background: #249b66; color: white; animation: ready-icon .85s ease-out; }
.ready .check { animation: check-in .35s ease-out; }
.failed { border-color: #e05252; }
/* 完成后短暂显示绿色反馈，随后保留可移除的附件胶囊。 */
@keyframes ready-pill { 0% { background: #167a4d; color: white; transform: scale(.96); } 45% { background: #167a4d; color: white; transform: scale(1.02); } 100% { background: var(--ai-surface); color: var(--ai-text); transform: scale(1); } }
@keyframes ready-icon { 0% { transform: scale(.7); } 45% { transform: scale(1.12); } 100% { transform: scale(1); } }
@keyframes check-in { from { opacity: 0; transform: scale(.5) rotate(-25deg); } to { opacity: 1; transform: scale(1) rotate(0); } }
@media (prefers-reduced-motion: reduce) { .ready, .ready .chip-icon, .ready .check { animation: none; } .chip-fill { transition: none; } }
</style>
