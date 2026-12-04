<template>
  <div
    class="segmented"
    role="group"
    :aria-label="label"
  >
    <button
      v-for="option in options"
      :key="option.value"
      type="button"
      class="segmented__item"
      :class="{ 'is-active': option.value === modelValue }"
      :aria-pressed="option.value === modelValue"
      @click="$emit('update:modelValue', option.value)"
    >
      <span>{{ option.label }}</span>
      <span v-if="option.count !== undefined" class="segmented__count">{{ option.count }}</span>
    </button>
  </div>
</template>

<script setup>
// 分段筛选控件：单选，支持可选的计数徽标
defineProps({
  modelValue: { type: String, required: true },
  options: { type: Array, required: true },
  label: { type: String, default: '筛选' },
})
defineEmits(['update:modelValue'])
</script>

<style scoped>
.segmented {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 3px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  background: rgba(255, 255, 255, 0.55);
}

.segmented__item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 14px;
  border-radius: var(--radius-pill);
  font-size: var(--text-sm);
  color: var(--ink-soft);
  transition:
    color var(--dur-fast) ease,
    background-color var(--dur-fast) ease,
    box-shadow var(--dur-fast) ease;
}

.segmented__item:hover {
  color: var(--ink);
}

.segmented__item.is-active {
  background: var(--bg-warm);
  color: var(--accent-strong);
  box-shadow: var(--shadow-1);
}

.segmented__count {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.segmented__item.is-active .segmented__count {
  color: var(--accent);
}
</style>
