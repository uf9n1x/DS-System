<template>
  <Teleport to="body">
    <div
      v-if="state"
      class="fixed inset-0 z-[130] flex items-center justify-center bg-slate-900/40 p-4"
      @click.self="cancel"
    >
      <form
        ref="dialog"
        class="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-2xl"
        role="dialog"
        aria-modal="true"
        :aria-label="state.title"
        @submit.prevent="submit"
      >
        <h3 class="text-lg font-semibold text-slate-900">{{ state.title }}</h3>
        <label v-if="state.label" class="mt-4 block text-sm text-slate-600">
          {{ state.label }}
        </label>
        <input
          ref="input"
          v-model="value"
          data-autofocus
          class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
          :placeholder="state.placeholder"
        />
        <div class="mt-6 flex justify-end gap-3">
          <button
            type="button"
            class="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"
            @click="cancel"
          >
            {{ state.cancelText }}
          </button>
          <button
            type="submit"
            class="rounded-lg bg-primary-600 px-4 py-2 text-sm font-medium text-white hover:bg-primary-700"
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
