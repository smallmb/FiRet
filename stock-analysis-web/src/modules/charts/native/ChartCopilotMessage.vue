<script setup lang="ts">
import { computed, inject, onBeforeUnmount, ref } from 'vue'
import { ActionBarPrimitiveCopy, AttachmentPrimitiveName, AttachmentPrimitiveRoot, AttachmentPrimitiveThumb, MessagePrimitiveAttachments,
  MessagePrimitiveParts, MessagePrimitiveRoot, useAui, useAuiState } from '@assistant-ui/vue'
import { AlertDialogRoot, AlertDialogPortal, AlertDialogOverlay, AlertDialogContent, AlertDialogTitle, AlertDialogDescription,
  AlertDialogCancel, ContextMenuRoot, ContextMenuTrigger, ContextMenuContent,
  ContextMenuItem, ContextMenuSeparator } from 'reka-ui'
import { Check, Copy, RefreshCw, Trash2, Volume2, VolumeX } from '@lucide/vue'
import ChartCopilotText from './ChartCopilotText.vue'
import CopilotResearchChain from './CopilotResearchChain.vue'
import CopilotThinkingDots from './CopilotThinkingDots.vue'
import { messageSkillsKey } from './copilot-input'
import { isWaitingForActivity } from './thinking-visibility'

// 每条消息在 SDK 提供的消息作用域内读取角色。
const aui = useAui()
const role = useAuiState(state => state.message.role)
const savedSkillName = useAuiState(state => state.message.metadata.custom.skillName)
const messageId = useAuiState(state => state.message.id)
const messageSkills = inject(messageSkillsKey)
const skillName = computed(() => savedSkillName.value || messageSkills?.get(messageId.value))
const copied = useAuiState(state => state.message.isCopied)
const running = useAuiState(state => state.message.status?.type === 'running')
const threadRunning = useAuiState(state => state.thread.isRunning)
const isLast = useAuiState(state => state.message.isLast)
const speaking = useAuiState(state => state.message.speech?.status.type === 'running' || state.message.speech?.status.type === 'starting')
const hasText = useAuiState(state => state.message.parts.some(part => part.type === 'text' && !!part.text.trim()))
const waiting = useAuiState(state => state.message.role === 'assistant' && isWaitingForActivity(
  state.message.status?.type === 'running' || (state.message.isLast && state.thread.isRunning),
  state.message.parts,
))
const canSpeak = typeof window.speechSynthesis !== 'undefined'
const confirmation = ref(false)
const actionError = ref('')
const bubble = ref<HTMLElement>()
const pointAnchor = ref<HTMLElement>()
const usePointAnchor = ref(false)
const menuPoint = ref({ x: 0, y: 0 })
const menuOpen = ref(false)
const menuBoundary = ref<HTMLElement | null>(null)
let copyTimer: ReturnType<typeof setTimeout> | undefined
onBeforeUnmount(() => clearTimeout(copyTimer))
const partComponents = { ChainOfThought: CopilotResearchChain }

// 菜单随对应消息滚动，并以会话可视区域作为定位边界。
function updateMenuOpen(open: boolean) {
  menuOpen.value = open
  if (open) menuBoundary.value = bubble.value?.closest<HTMLElement>('.thread-viewport') ?? null
}

// 长消息的上下边缘都不可见时，菜单贴近右键位置，仍随消息滚动。
function positionMenu(event: MouseEvent) {
  if (!bubble.value) return
  const rect = bubble.value.getBoundingClientRect()
  const viewport = bubble.value.closest('.thread-viewport')?.getBoundingClientRect()
  if (!viewport) { usePointAnchor.value = false; return }
  usePointAnchor.value = viewport.bottom - rect.bottom < 180 && rect.top - viewport.top < 180
  menuPoint.value = {
    x: role.value === 'user' ? rect.right : rect.left,
    y: event.clientY || Math.max(rect.top, viewport.top) + 24,
  }
  menuPoint.value = { x: menuPoint.value.x - rect.left, y: menuPoint.value.y - rect.top }
}

// 较早的回复重新生成时会替换后续对话，先确认用户的选择。
function regenerate() {
  if (!isLast.value) { confirmation.value = true; return }
  aui.message.reload()
}
async function copyMessage() {
  try {
    await navigator.clipboard.writeText(aui.message.getCopyText())
    aui.message.setIsCopied(true)
    clearTimeout(copyTimer)
    copyTimer = setTimeout(() => aui.message.setIsCopied(false), 3000)
  } catch { actionError.value = '复制失败，请检查浏览器的剪贴板权限。' }
}
async function confirmAction() {
  confirmation.value = false
  actionError.value = ''
  aui.message.reload()
}

// 删除成功后柔化气泡并收起占位，后续消息随高度变化自然补位。
async function deleteMessage() {
  actionError.value = ''
  let animation: Animation | undefined
  try {
    const element = bubble.value?.closest<HTMLElement>('.message')
    if (element && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      const height = element.getBoundingClientRect().height
      const margin = getComputedStyle(element).marginBottom
      element.style.overflow = 'hidden'
      animation = element.animate([
        { height: `${height}px`, marginBottom: margin, opacity: 1, filter: 'blur(0px)' },
        { height: `${height}px`, marginBottom: margin, opacity: 0, filter: 'blur(8px)', offset: 0.48 },
        { height: '0px', marginBottom: '0px', opacity: 0, filter: 'blur(8px)' },
      ], { duration: 300, easing: 'ease-in-out', fill: 'forwards' })
      await animation.finished
    }
    await aui.message.delete()
  } catch (error) { actionError.value = error instanceof Error ? error.message : '删除消息失败。' }
  finally {
    animation?.cancel()
    if (bubble.value) bubble.value.closest<HTMLElement>('.message')?.style.removeProperty('overflow')
  }
}
</script>

<template>
  <MessagePrimitiveRoot class="message" :class="[role, { 'menu-open': menuOpen }]" :aria-label="role === 'user' ? '你的消息' : 'FiReT 助手的消息'">
    <ContextMenuRoot :open="menuOpen" :modal="false" @update:open="updateMenuOpen">
      <ContextMenuTrigger as-child>
    <div ref="bubble" class="message-bubble" @contextmenu.capture="positionMenu">
      <span v-if="usePointAnchor" ref="pointAnchor" class="menu-point" aria-hidden="true"
        :style="{ left: `${menuPoint.x}px`, top: `${menuPoint.y}px` }" />
      <span v-if="waiting" class="thinking-indicator" role="status" aria-label="正在思考"><CopilotThinkingDots /></span>
      <span v-if="typeof skillName === 'string'" class="skill-name">{{ skillName }}</span>
      <MessagePrimitiveParts :components="partComponents">
        <template #text><ChartCopilotText /></template>
      </MessagePrimitiveParts>
      <div v-if="role === 'user'" class="message-attachments">
        <MessagePrimitiveAttachments>
          <AttachmentPrimitiveRoot class="message-file"><AttachmentPrimitiveThumb /><AttachmentPrimitiveName /></AttachmentPrimitiveRoot>
        </MessagePrimitiveAttachments>
      </div>
    </div>
      </ContextMenuTrigger>
        <ContextMenuContent class="copilot-message-menu" :loop="true" :reference="usePointAnchor ? pointAnchor : bubble"
          side="bottom" :align="role === 'user' ? 'end' : 'start'" :side-offset="5"
          position-strategy="absolute" :collision-boundary="menuBoundary ?? undefined"
          :collision-padding="{ top: 54, bottom: 80, left: 8, right: 8 }" hide-when-detached>
          <ContextMenuItem :disabled="!hasText || running" class="message-menu-button" @select="copyMessage">
            <span>复制</span><Copy :size="15" />
          </ContextMenuItem>
          <ContextMenuItem v-if="role === 'assistant'" :disabled="threadRunning" class="message-menu-button" @select="regenerate">
            <span>重新生成</span><RefreshCw :size="15" />
          </ContextMenuItem>
          <ContextMenuItem v-if="canSpeak" :disabled="!hasText || running" class="message-menu-button"
            @select="speaking ? aui.message.stopSpeaking() : aui.message.speak()">
            <span>{{ speaking ? '停止朗读' : '朗读' }}</span><VolumeX v-if="speaking" :size="15" /><Volume2 v-else :size="15" />
          </ContextMenuItem>
          <ContextMenuSeparator class="message-menu-separator" />
          <ContextMenuItem :disabled="threadRunning" class="message-menu-button danger" @select="deleteMessage">
            <span>删除</span><Trash2 :size="15" />
          </ContextMenuItem>
        </ContextMenuContent>
    </ContextMenuRoot>
    <AlertDialogRoot :open="confirmation" @update:open="open => { if (!open) confirmation = false }">
      <AlertDialogPortal>
        <AlertDialogOverlay class="message-dialog-overlay" />
        <AlertDialogContent class="message-dialog">
          <AlertDialogTitle>重新生成这条回复？</AlertDialogTitle>
          <AlertDialogDescription>这条回复之后的消息将被移除，并重新生成回复。</AlertDialogDescription>
          <div class="dialog-actions">
            <AlertDialogCancel>取消</AlertDialogCancel>
            <button type="button" @click="confirmAction">重新生成</button>
          </div>
        </AlertDialogContent>
      </AlertDialogPortal>
    </AlertDialogRoot>
    <p v-if="actionError" class="message-error" role="alert">{{ actionError }}</p>
    <div v-if="!running" class="message-actions">

        <ActionBarPrimitiveCopy :data-cursor-hint="copied ? '已复制' : '复制消息'" :aria-description="copied ? '已复制' : '复制消息'" class="message-action" :aria-label="copied ? '已复制' : '复制消息'">
          <Check v-if="copied" :size="14" /><Copy v-else :size="14" />
        </ActionBarPrimitiveCopy>

    </div>
  </MessagePrimitiveRoot>
</template>

<style scoped>
.message { position: relative; display: flex; flex-direction: column; align-items: flex-start; margin: 0 0 16px; min-width: 0; font-size: 14px; font-weight: 400; }
.message.user { align-items: flex-end; }
.message.menu-open { z-index: 5; }
/* 气泡使用主题混合色，避免长回复反复合成背景时出现条纹。 */
.message-bubble {
  position: relative; box-sizing: border-box; width: fit-content; max-width: 96%; padding: 11px 15px;
  border-radius: 19px 19px 19px 6px; color: var(--color-text-primary);
  background-color: color-mix(in srgb, #769ac0 15%, var(--color-bg-primary));
  background-image: radial-gradient(ellipse at 15% 0%, #ffffff24, transparent 65%), radial-gradient(ellipse at 85% 100%, #b0c9e328, transparent 55%);
  animation: cirrus-in .24s ease-out; overflow-wrap: anywhere;
}
.menu-point { position: absolute; width: 1px; height: 1px; pointer-events: none; }
.user .message-bubble {
  max-width: 88%; border-radius: 19px 19px 6px 19px; color: #fff;
  background-color: #2469b5e8;
  background-image: radial-gradient(ellipse at 15% 0%, #ffffff26, transparent 70%);
}
.message-actions { position: absolute; top: 100%; left: 0; z-index: 1; display: flex; opacity: 0; pointer-events: none; transition: opacity .15s ease; }
.user .message-actions { left: auto; right: 0; }
.message:hover .message-actions, .message:focus-within .message-actions { opacity: 1; pointer-events: auto; }
.message-action { display: grid; place-items: center; width: 22px; height: 22px; padding: 0; border: 0; border-radius: 7px; background: var(--color-bg-primary); color: var(--color-text-secondary); cursor: pointer; }
.message-action:hover { background: #787b8626; color: var(--color-text-primary); }
/* 菜单贴在当前消息下方，空间不足时由组件库翻转。 */
:global(.copilot-message-menu), :global(.message-dialog) {
  z-index: 10; color: var(--color-text-primary); background: var(--color-bg-primary);
  border: 1px solid #787b8640; border-radius: 13px; box-shadow: 0 8px 24px #0003;
}
:global(.copilot-message-menu) {
  min-width: 190px; padding: 5px; border: 0; border-radius: 15px;
  background: color-mix(in srgb, color-mix(in srgb, #6886a8 42%, var(--color-bg-primary)) 90%, transparent);
  box-shadow: 0 5px 16px #0002;
  backdrop-filter: blur(22px) saturate(130%); -webkit-backdrop-filter: blur(22px) saturate(130%);
  transform-origin: var(--reka-context-menu-content-transform-origin); animation: menu-in .16s ease-out;
}
:global(.message-menu-button) {
  display: flex; align-items: center; justify-content: space-between; gap: 18px; width: 100%;
  box-sizing: border-box; padding: 8px 10px; border: 0; border-radius: 7px; background: transparent;
  color: inherit; font: inherit; font-size: 13px; cursor: pointer; outline: none;
}
:global(.message-menu-button[data-highlighted]), :global(.message-menu-button:hover) { background: #787b8626; }
:global(.message-menu-button[data-disabled]) { opacity: .45; cursor: default; }
:global(.message-menu-button.danger) { color: #e34c58; }
:global(.message-menu-separator) { height: 1px; margin: 3px 5px; background: #787b8630; }
@keyframes menu-in { from { opacity: 0; transform: scale(.96); } to { opacity: 1; transform: scale(1); } }
:global(.message-dialog-overlay) { position: fixed; inset: 0; z-index: 2201; background: #0005; }
:global(.message-dialog) { position: fixed; z-index: 2202; top: 50%; left: 50%; transform: translate(-50%, -50%); width: min(320px, 90vw); padding: 18px; }
:global(.message-dialog p) { font-size: 13px; color: var(--color-text-secondary); }
:global(.dialog-actions) { display: flex; justify-content: flex-end; gap: 8px; }
:global(.dialog-actions button) { padding: 6px 12px; border: 1px solid #787b8640; border-radius: 7px; background: transparent; color: inherit; cursor: pointer; }
.message-error { color: #e34c58; font-size: 12px; }
.thinking-indicator { display: inline-flex; align-items: center; padding: 4px; color: var(--ai-accent); }
@keyframes cirrus-in {
  from { opacity: 0; }
  to { opacity: 1; }
}
@media (prefers-reduced-motion: reduce) {
  .message-bubble { animation: none; }
  .message-actions { transition: none; }
  :global(.copilot-message-menu) { animation: none; }
}
@media (hover: none) {
  .message-actions { opacity: 1; pointer-events: auto; }
}
.skill-name { display: inline-block; margin-bottom: 5px; color: var(--ai-accent); font-size: 11px; }
/* 用户气泡上的技能使用浅色标签，保持文字清晰可读。 */
.user .skill-name {
  display: table; padding: 2px 7px; border-radius: 7px; background: #ffffff26;
  color: #fff; font-size: 12px; font-weight: 600; line-height: 18px;
}
.message-attachments { display: flex; flex-wrap: wrap; gap: 5px; }
.message-file { display: flex; align-items: center; gap: 5px; margin-top: 6px; padding: 5px 8px; border: 1px solid var(--ai-border); border-radius: 7px; font-size: 11px; overflow-wrap: anywhere; }
</style>
