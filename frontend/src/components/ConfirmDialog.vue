<template>
  <Teleport to="body">
    <div
      v-if="state"
      class="fixed inset-0 z-[130] flex items-center justify-center bg-slate-900/40 p-4"
      @click.self="cancel"
    >
      <div
        class="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-2xl"
        role="dialog"
        aria-modal="true"
        :aria-label="state.title"
        @keydown.esc="cancel"
      >
        <h3 class="text-lg font-semibold text-slate-900">{{ state.title }}</h3>
        <p v-if="state.message" class="mt-2 whitespace-pre-line text-sm leading-6 text-slate-600">
          {{ state.message }}
        </p>
        <div class="mt-6 flex justify-end gap-3">
          <button
            ref="cancelButton"
            class="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"
            @click="cancel"
          >
            {{ state.cancelText }}
          </button>
          <button
            class="rounded-lg px-4 py-2 text-sm font-medium text-white"
            :class="state.danger ? 'bg-red-600 hover:bg-red-700' : 'bg-primary-600 hover:bg-primary-700'"
            @click="confirm"
          >
            {{ state.confirmText }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useUiStore } from '../store/ui'

// 全局确认弹层
const ui = useUiStore()
const state = computed(() => ui.confirmState)
const cancelButton = ref(null)

// 打开时把焦点放到取消按钮，避免误操作
watch(state, async (value) => {
  if (value) {
    await nextTick()
    cancelButton.value?.focus()
  }
})

// 取消
function cancel() {
  ui.resolveConfirm(false)
}

// 确认
function confirm() {
  ui.resolveConfirm(true)
}
</script>
