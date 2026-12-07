<template>
  <Teleport to="body">
    <div
      v-if="state"
      class="dialog-overlay"
      @click.self="cancel"
    >
      <form
        ref="dialog"
        class="dialog"
        role="dialog"
        aria-modal="true"
        :aria-label="state.title"
        @submit.prevent="submit"
      >
        <h3 class="dialog__title">{{ state.title }}</h3>
        <label v-if="state.label" class="dialog__label">
          {{ state.label }}
        </label>
        <input
          ref="input"
          v-model="value"
          data-autofocus
          class="dialog__input"
          :placeholder="state.placeholder"
        />
        <div class="dialog__actions">
          <button
            type="button"
            class="dialog__btn dialog__btn--ghost"
            @click="cancel"
          >
            {{ state.cancelText }}
          </button>
          <button
            type="submit"
            class="dialog__btn dialog__btn--primary"
          >
            {{ state.confirmText }}
          </button>
        </div>
      </form>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useUiStore } from '../store/ui'
import { useFocusTrap } from '../composables/useFocusTrap'

// 全局输入弹层
const ui = useUiStore()
const state = computed(() => ui.promptState)
const dialog = ref(null)
const input = ref(null)
const value = ref('')
let focusFrame = 0

/**
 * 安排下一帧回调；jsdom 等环境没有 requestAnimationFrame 时退回定时器。
 *
 * @param {() => void} callback 帧回调
 * @returns {number} 帧或定时器 ID
 */
function requestFrame(callback) {
  if (typeof requestAnimationFrame === 'function') {
    return requestAnimationFrame(callback)
  }
  return setTimeout(callback, 16)
}

/**
 * 取消已安排的下一帧回调。
 *
 * @param {number} frameId 帧或定时器 ID
 * @returns {void}
 */
function cancelFrame(frameId) {
  if (!frameId) return
  if (typeof cancelAnimationFrame === 'function') {
    cancelAnimationFrame(frameId)
  } else {
    clearTimeout(frameId)
  }
}

/**
 * 聚焦输入框并全选当前值；弹层已关闭或元素不存在时静默跳过。
 *
 * @returns {void}
 */
function focusInput() {
  const element = input.value
  if (!element) return
  element.focus()
  element.select()
}

// 打开时填充默认值并聚焦；下一帧再兜底一次，防止父级 nextTick 抢焦点
watch(state, async (current) => {
  cancelFrame(focusFrame)
  focusFrame = 0
  if (!current) return
  value.value = current.defaultValue || ''
  await nextTick()
  focusInput()
  focusFrame = requestFrame(() => {
    focusFrame = 0
    // 用户若已在下一帧前开始输入，不要再 select 一次，避免打断键入
    if (document.activeElement !== input.value) focusInput()
  })
})

onBeforeUnmount(() => cancelFrame(focusFrame))

// 焦点陷阱：ESC 取消，关闭后归还焦点
useFocusTrap(dialog, computed(() => Boolean(state.value)), cancel)

// 提交输入
function submit() {
  ui.resolvePrompt(value.value)
}

// 取消输入
function cancel() {
  ui.resolvePrompt(null)
}
</script>

<style scoped>
.dialog-overlay {
  position: fixed;
  inset: 0;
  z-index: 130;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: var(--overlay);
}

.dialog {
  width: 100%;
  max-width: 440px;
  padding: 24px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-lg);
  background: var(--paper-raised);
  box-shadow: var(--shadow-3);
}

.dialog__title {
  font-family: var(--font-display);
  font-size: var(--text-xl);
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--ink);
}

.dialog__label {
  display: block;
  margin-top: 16px;
  font-size: var(--text-sm);
  color: var(--ink-soft);
}

.dialog__input {
  width: 100%;
  height: 40px;
  margin-top: 8px;
  padding: 0 12px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  font-size: var(--text-sm);
  color: var(--ink);
  outline: none;
  transition:
    border-color var(--dur-fast) ease,
    box-shadow var(--dur-fast) ease;
}

.dialog__input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}

.dialog__actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 24px;
}

.dialog__btn {
  height: 40px;
  padding: 0 18px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  font-size: var(--text-sm);
  transition:
    background-color var(--dur-fast) ease,
    border-color var(--dur-fast) ease;
}

.dialog__btn--ghost {
  border-color: var(--rule-strong);
  color: var(--ink);
}

.dialog__btn--ghost:hover {
  background: var(--paper-sunken);
}

.dialog__btn--primary {
  background: var(--accent);
  color: var(--paper-raised);
}

.dialog__btn--primary:hover {
  background: var(--accent-strong);
}
</style>
