<template>
  <div class="empty">
    <span class="empty__icon" aria-hidden="true">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4">
        <path d="M3.5 7.5a2 2 0 0 1 2-2h3.6l1.8 2h7.6a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z" />
      </svg>
    </span>
    <p class="empty__text">{{ text }}</p>
    <p v-if="description" class="empty__description">{{ description }}</p>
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
  description: { type: String, default: '' },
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
  gap: 10px;
  padding: var(--space-7) var(--space-4);
  color: var(--ink-faint);
}

.empty__icon {
  display: grid;
  width: 48px;
  height: 48px;
  place-items: center;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--paper-sunken);
}

.empty__icon svg {
  width: 24px;
  height: 24px;
}

.empty__text {
  font-family: var(--font-display);
  font-size: var(--text-xl);
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--ink);
}

.empty__description {
  max-width: 34ch;
  font-size: var(--text-sm);
  color: var(--ink-soft);
  text-align: center;
}

.empty__action {
  height: 40px;
  margin-top: 4px;
  padding: 0 18px;
  border-radius: var(--radius-sm);
  background: var(--accent);
  color: var(--paper-raised);
  font-size: var(--text-sm);
  font-weight: 500;
  transition: background-color var(--dur-fast) ease;
}

.empty__action:hover {
  background: var(--accent-strong);
}
</style>
