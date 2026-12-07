<template>
  <span v-if="restricted" class="badge badge--restricted">受限</span>
  <span v-else-if="permission" :class="['badge', tone]">{{ label }}</span>
</template>

<script setup>
import { computed } from 'vue'
import { permissionLabel } from '../utils/permission'

// 权限徽标：三档权限与受限状态
const props = defineProps({
  permission: { type: String, default: null },
  restricted: { type: Boolean, default: false },
})

const label = computed(() => permissionLabel(props.permission))

const tone = computed(() => `badge--${props.permission || 'unknown'}`)
</script>

<style scoped>
.badge {
  display: inline-flex;
  height: 18px;
  align-items: center;
  padding: 0 7px;
  border: 1px solid transparent;
  border-radius: var(--radius-xs);
  font-size: 11px;
  line-height: 1;
  white-space: nowrap;
}

.badge--manage {
  border-color: rgba(156, 59, 46, 0.16);
  background: var(--accent-soft);
  color: var(--accent-strong);
}

.badge--edit {
  border-color: rgba(148, 101, 28, 0.18);
  background: rgba(148, 101, 28, 0.08);
  color: var(--warning);
}

.badge--view {
  border-color: rgba(51, 88, 122, 0.18);
  background: rgba(51, 88, 122, 0.08);
  color: var(--info);
}

.badge--restricted {
  border-color: var(--rule);
  background: var(--paper-sunken);
  color: var(--ink-faint);
}
</style>
