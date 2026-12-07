<template>
  <Teleport to="body">
    <div
      class="pointer-events-none fixed bottom-5 right-5 z-[120] flex w-80 max-w-[calc(100vw-2rem)] flex-col gap-2"
      aria-live="polite"
    >
      <TransitionGroup name="toast">
        <div
          v-for="item in ui.toasts"
          :key="item.id"
          class="toast pointer-events-auto"
          :class="typeClass(item.type)"
        >
          <span class="toast__message">{{ item.message }}</span>
          <button
            class="toast__close"
            aria-label="关闭提示"
            @click="ui.dismissToast(item.id)"
          >
            ×
          </button>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<script setup>
import { useUiStore } from '../store/ui'

// 全局 toast 容器
const ui = useUiStore()

// 按类型返回配色
function typeClass(type) {
  return {
    success: 'toast--success',
    error: 'toast--error',
    info: 'toast--info',
  }[type] || 'toast--info'
}
</script>

<style scoped>
.toast {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 12px 14px;
  border: 1px solid var(--rule);
  border-left-width: 3px;
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  box-shadow: var(--shadow-2);
  color: var(--ink);
}

.toast--success {
  border-left-color: var(--success);
}

.toast--error {
  border-left-color: var(--danger);
}

.toast--info {
  border-left-color: var(--info);
}

.toast__message {
  flex: 1;
  font-size: var(--text-sm);
  line-height: 1.6;
  white-space: pre-line;
}

.toast__close {
  margin-top: 1px;
  padding: 0 4px;
  border-radius: var(--radius-xs);
  color: var(--ink-faint);
  font-size: 16px;
  line-height: 1;
}

.toast__close:hover {
  background: var(--paper-sunken);
  color: var(--ink);
}

.toast-enter-active,
.toast-leave-active {
  transition:
    opacity var(--dur-fast) ease,
    transform var(--dur-fast) ease;
}
.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(8px);
}

@media (prefers-reduced-motion: reduce) {
  .toast-enter-active,
  .toast-leave-active {
    transition: none;
  }
}
</style>
