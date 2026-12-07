<template>
  <Teleport to="body">
    <div
      v-if="state"
      class="dialog-overlay"
      @click.self="cancel"
    >
      <div
        ref="dialog"
        class="dialog"
        role="dialog"
        aria-modal="true"
        :aria-label="state.title"
      >
        <h3 class="dialog__title">{{ state.title }}</h3>
        <p v-if="state.message" class="dialog__message">
          {{ state.message }}
        </p>
        <div class="dialog__actions">
          <button
            data-autofocus
            class="dialog__btn dialog__btn--ghost"
            @click="cancel"
          >
            {{ state.cancelText }}
          </button>
          <button
            class="dialog__btn"
            :class="state.danger ? 'dialog__btn--danger' : 'dialog__btn--primary'"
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
import { computed, ref } from 'vue'
import { useUiStore } from '../store/ui'
import { useFocusTrap } from '../composables/useFocusTrap'

// 全局确认弹层
const ui = useUiStore()
const state = computed(() => ui.confirmState)
const dialog = ref(null)

// 焦点陷阱：打开聚焦取消按钮，ESC 取消，关闭归还焦点
useFocusTrap(dialog, computed(() => Boolean(state.value)), cancel)

// 取消
function cancel() {
  ui.resolveConfirm(false)
}

// 确认
function confirm() {
  ui.resolveConfirm(true)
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

.dialog__message {
  margin-top: 10px;
  font-size: var(--text-sm);
  line-height: 1.7;
  color: var(--ink-soft);
  white-space: pre-line;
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
    border-color var(--dur-fast) ease,
    color var(--dur-fast) ease;
}

.dialog__btn--ghost {
  border-color: var(--rule-strong);
  background: transparent;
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

.dialog__btn--danger {
  border-color: var(--danger-line-strong);
  background: transparent;
  color: var(--danger);
}

.dialog__btn--danger:hover {
  background: var(--danger-soft);
}
</style>
