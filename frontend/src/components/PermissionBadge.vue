<template>
  <span v-if="restricted" class="badge bg-slate-100 text-slate-500">受限</span>
  <span v-else-if="permission" :class="['badge', tone]">{{ label }}</span>
</template>

<script setup>
import { computed } from 'vue'

// 权限徽标：三档权限与受限状态
const props = defineProps({
  permission: { type: String, default: null },
  restricted: { type: Boolean, default: false },
})

const label = computed(() => ({
  view: '只读',
  edit: '可编辑',
  manage: '可管理',
}[props.permission] || ''))

const tone = computed(() => ({
  view: 'bg-info-100 text-info-700',
  edit: 'bg-warning-100 text-warning-700',
  manage: 'bg-success-100 text-success-700',
}[props.permission] || 'bg-slate-100 text-slate-500'))
</script>

<style scoped>
.badge {
  display: inline-flex;
  align-items: center;
  padding: 0 6px;
  height: 18px;
  border-radius: 4px;
  font-size: 11px;
  line-height: 1;
  white-space: nowrap;
}
</style>
