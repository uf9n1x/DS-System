<template>
  <span class="status-pill" :class="`is-${status}`">{{ label }}</span>
</template>

<script setup>
import { computed } from 'vue'

// 状态胶囊：用户、版本、抽取状态共用
const props = defineProps({
  status: { type: String, default: '' },
})

const label = computed(() => ({
  pending: '待审核',
  active: '正常',
  disabled: '已停用',
  ok: '已索引',
  failed: '索引失败',
}[props.status] || props.status || '—'))
</script>

<style scoped>
.status-pill {
  display: inline-flex;
  height: 20px;
  align-items: center;
  padding: 0 8px;
  border-radius: var(--radius-xs);
  font-size: 11px;
  white-space: nowrap;
}

.is-pending {
  background: var(--warning-soft);
  color: var(--warning);
}

.is-active,
.is-ok {
  background: var(--success-soft);
  color: var(--success);
}

.is-disabled,
.is-failed {
  background: var(--danger-soft);
  color: var(--danger);
}
</style>
