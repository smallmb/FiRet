<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { Cursor, CursorContainer, CursorProvider } from '@animate-ui/vue/primitives/cursor'

// 仅在支持悬停的设备上启用全站光标，保留系统的无障碍显示偏好。
const enabled = ref(false)
const modal = ref<HTMLDialogElement | null>(null)
const hint = ref('')
const hintElement = shallowRef<HTMLElement | null>(null)
let pointerX = 0
let pointerY = 0
let media: MediaQueryList | undefined
let dialogs: MutationObserver | undefined

// 提示文字贴在光标旁，靠近窗口边缘时自动换边。
function positionHint(): void {
  const element = hintElement.value
  if (!element) return
  const { width, height } = element.getBoundingClientRect()
  const x = pointerX + 18 + width > window.innerWidth - 8
    ? Math.max(8, pointerX - width - 8) : pointerX + 18
  const y = Math.max(8, Math.min(pointerY + 10, window.innerHeight - height - 8))
  element.style.transform = `translate3d(${x}px, ${y}px, 0)`
}

function updateHint(event: PointerEvent): void {
  if (event.pointerType === 'touch') return
  pointerX = event.clientX
  pointerY = event.clientY
  const target = event.target instanceof Element ? event.target.closest<HTMLElement>('[data-cursor-hint]') : null
  const text = target?.dataset.cursorHint || ''
  if (text !== hint.value) {
    hint.value = text
    void nextTick(positionHint)
  } else if (text) {
    positionHint()
  }
}

function clearHint(event?: PointerEvent): void {
  if (!event || event.relatedTarget === null) hint.value = ''
}

function refreshHint(): void {
  const target = document.elementFromPoint(pointerX, pointerY)?.closest<HTMLElement>('[data-cursor-hint]')
  hint.value = target?.dataset.cursorHint || ''
  void nextTick(positionHint)
}
function updatePreference() {
  enabled.value = !!media?.matches
}
function updateModal() {
  // 原生模态框位于浏览器顶层，光标随之移入，保持可见。
  const open = document.querySelectorAll<HTMLDialogElement>('dialog:modal')
  modal.value = open[open.length - 1] || null
}
function handleScroll(): void { if (hint.value) refreshHint() }
function handleBlur(): void { hint.value = '' }
onMounted(() => {
  media = window.matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference) and (forced-colors: none)')
  updatePreference()
  media.addEventListener('change', updatePreference)
  dialogs = new MutationObserver(updateModal)
  dialogs.observe(document.body, { subtree: true, attributes: true, attributeFilter: ['open'], childList: true })
  updateModal()
  window.addEventListener('pointerover', updateHint, { passive: true, capture: true })
  window.addEventListener('pointermove', updateHint, { passive: true, capture: true })
  window.addEventListener('pointerout', clearHint, { passive: true, capture: true })
  window.addEventListener('scroll', handleScroll, { passive: true, capture: true })
  window.addEventListener('blur', handleBlur)
})
onBeforeUnmount(() => {
  media?.removeEventListener('change', updatePreference)
  dialogs?.disconnect()
  window.removeEventListener('pointerover', updateHint, true)
  window.removeEventListener('pointermove', updateHint, true)
  window.removeEventListener('pointerout', clearHint, true)
  window.removeEventListener('scroll', handleScroll, true)
  window.removeEventListener('blur', handleBlur)
})
</script>

<template>
  <CursorProvider v-if="enabled" global>
    <Teleport :to="modal || 'body'">
      <CursorContainer class="global-pointer" aria-hidden="true">
        <Cursor class="global-pointer-arrow">
          <svg viewBox="0 0 32 32" width="23" height="23" aria-hidden="true">
            <path d="M5 3.5Q3 2.8 3.8 5.3L12 27.4Q13.2 30 14.4 27.3L18 18.5 27.7 15Q30.5 13.8 27.7 12.5Z"
              fill="#2476df" stroke="white" stroke-width="2.7" stroke-linejoin="round" />
          </svg>
        </Cursor>
        <span v-if="hint" ref="hintElement" class="global-pointer-hint">{{ hint }}</span>
      </CursorContainer>
    </Teleport>
  </CursorProvider>
</template>

<style>
.global-pointer { display: contents; }
.global-pointer-arrow { filter: drop-shadow(0 1px 2px #174b9860); }
.global-pointer-hint {
  position: fixed; top: 0; left: 0; z-index: 9998; pointer-events: none;
  box-sizing: border-box; max-width: min(320px, calc(100vw - 32px)); max-height: calc(100vh - 16px);
  padding: 3px 7px; border-radius: 6px; background: #2476df; color: #fff;
  font: 600 13px/1.45 -apple-system, BlinkMacSystemFont, 'Microsoft YaHei', sans-serif;
  white-space: pre-line; overflow-wrap: anywhere;
  box-shadow: 0 1px 4px #174b9840;
}
</style>
