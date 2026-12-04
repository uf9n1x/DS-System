<template>
  <div class="empty">
    <span class="empty__icon" aria-hidden="true">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4">
        <path d="M3.5 7.5a2 2 0 0 1 2-2h3.6l1.8 2h7.6a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z" />
      </svg>
    </span>
    <p class="empty__text">{{ text }}</p>
    <button
      v-if="actionLabel"
      type="button"
      class="empty__action"
      @click="$emit('action')"
    >
      {{ actionLabel }}
    </button>
    <slot />
  </div>
</template>

<script setup>
// 通用空状态：可选一个主动作，不附加解释性文案
defineProps({
  text: { type: String, default: '暂无内容' },
  actionLabel: { type: String, default: '' },
})
defineEmits(['action'])
</script>

<style scoped>
.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--space-3);
  padding: var(--space-8) var(--space-4);
  color: var(--ink-faint);
}

.empty__icon {
  display: grid;
  width: 52px;
  height: 52px;
  place-items: center;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.5);
}

.empty__icon svg {
  width: 24px;
  height: 24px;
}

.empty__text {
  font-size: var(--text-sm);
}

.empty__action {
  height: 36px;
  padding: 0 var(--space-4);
  border-radius: var(--radius-pill);
  background: var(--accent);
  color: #fff;
  font-size: var(--text-sm);
  font-weight: 500;
  transition: background-color var(--dur-fast) ease;
}

.empty__action:hover {
  background: var(--accent-strong);
}
</style>
