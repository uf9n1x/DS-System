<template>
  <div v-if="visible" class="conflict-overlay">
    <div class="conflict-dialog" role="dialog" aria-modal="true" aria-label="记录已被修改">
      <h3 class="conflict-dialog__title">记录已被修改</h3>
      <p class="conflict-dialog__message">{{ message }}</p>
      <div class="conflict-dialog__actions">
        <button type="button" class="conflict-btn" @click="$emit('reload')">重新加载</button>
        <button type="button" class="conflict-btn conflict-btn--danger" @click="$emit('overwrite')">
          覆盖
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
// 乐观锁冲突弹窗：覆盖或重新加载
defineProps({
  visible: { type: Boolean, default: false },
  message: { type: String, default: '' },
})
defineEmits(['overwrite', 'reload'])
</script>

<style scoped>
.conflict-overlay {
  position: fixed;
  inset: 0;
  z-index: 130;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: var(--overlay);
}

.conflict-dialog {
  width: 100%;
  max-width: 440px;
  padding: 24px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-lg);
  background: var(--paper-raised);
  box-shadow: var(--shadow-3);
}

.conflict-dialog__title {
  font-family: var(--font-display);
  font-size: var(--text-xl);
  font-weight: 600;
  color: var(--ink);
}

.conflict-dialog__message {
  margin-top: 10px;
  font-size: var(--text-sm);
  line-height: 1.7;
  color: var(--ink-soft);
}

.conflict-dialog__actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 24px;
}

.conflict-btn {
  height: 40px;
  padding: 0 18px;
  border: 1px solid var(--rule-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-sm);
  color: var(--ink);
}

.conflict-btn:hover {
  background: var(--paper-sunken);
}

.conflict-btn--danger {
  border-color: var(--danger-line-strong);
  background: transparent;
  color: var(--danger);
}

.conflict-btn--danger:hover {
  background: var(--danger-soft);
}
</style>
