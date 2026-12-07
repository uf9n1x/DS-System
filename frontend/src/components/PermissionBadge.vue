<template>
  <span v-if="restricted" class="badge bg-slate-100 text-slate-500">受限</span>
  <span v-else-if="permission" :class="['badge', tone]">{{ label }}</span>
</template>

<script setup>
import { computed } from 'vue'
import { permissionLabel, permissionTone } from '../utils/permission'

// 权限徽标：三档权限与受限状态
const props = defineProps({
  permission: { type: String, default: null },
  restricted: { type: Boolean, default: false },
})

const label = computed(() => permissionLabel(props.permission))

const tone = computed(() => permissionTone(props.permission))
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
