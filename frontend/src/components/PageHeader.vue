<template>
  <header class="page-header">
    <div class="page-header__text">
      <h1 class="page-header__title">{{ title }}</h1>
      <span v-if="meta" class="page-header__meta">{{ meta }}</span>
    </div>
    <div v-if="$slots.actions" class="page-header__actions">
      <slot name="actions" />
    </div>
  </header>
</template>

<script setup>
// 页面头部：标题、计数与右侧操作区
defineProps({
  title: { type: String, required: true },
  meta: { type: String, default: '' },
})
</script>

<style scoped>
.page-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
}

.page-header__text {
  display: flex;
  align-items: baseline;
  gap: var(--space-3);
  min-width: 0;
}

.page-header__title {
  overflow: hidden;
  font-size: var(--text-2xl);
  font-weight: 700;
  letter-spacing: -0.03em;
  color: var(--ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.page-header__meta {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.page-header__actions {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}
</style>
