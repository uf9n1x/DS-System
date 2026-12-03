<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <h1 class="text-xl font-semibold">用户组</h1>
      <button class="btn-primary" @click="createGroup">新建用户组</button>
    </div>

    <EmptyState v-if="!groups.length" text="还没有用户组" />
    <div v-else class="space-y-3">
      <div v-for="group in groups" :key="group.id"
           class="rounded-lg border border-slate-200 bg-white p-4">
        <div class="flex items-center justify-between">
          <div>
            <h3 class="text-sm font-medium text-slate-800">{{ group.name }}</h3>
            <p class="text-xs text-slate-500">{{ group.description || '无说明' }} · {{ group.member_count }} 人</p>
          </div>
          <div class="flex gap-2">
            <button class="text-xs text-primary-600" @click="editMembers(group)">管理成员</button>
            <button class="text-xs text-danger-600" @click="removeGroup(group)">删除</button>
          </div>
        </div>
        <div class="mt-2 flex flex-wrap gap-1">
          <span v-for="memberId in group.member_ids" :key="memberId"
                class="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
            {{ usernameOf(memberId) }}
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { adminApi } from '../api/admin'
import { errorMessage } from '../api/client'
import { useUiStore } from '../store/ui'
import EmptyState from '../components/EmptyState.vue'

// 用户组管理：建组、管理成员、删除
const groups = ref([])
const users = ref([])
const ui = useUiStore()

// 用户名映射
function usernameOf(userId) {
  return users.value.find((item) => item.id === userId)?.username || userId
}

// 加载组与用户
async function load() {
  try {
    const [groupResponse, userResponse] = await Promise.all([
      adminApi.groups(),
      adminApi.users(),
    ])
    groups.value = groupResponse.data.groups
    users.value = userResponse.data.users
  } catch (error) {
    ui.toast(errorMessage(error, '加载用户组失败'), 'error')
  }
}

// 新建组
async function createGroup() {
  const name = await ui.prompt({
    title: '新建用户组',
    label: '用户组名称',
  })
  if (!name) return
  const description = await ui.prompt({
    title: '用户组说明',
    label: '说明（可空）',
  }) || ''
  try {
    await adminApi.createGroup({ name, description })
    await load()
  } catch (error) {
    ui.toast(errorMessage(error, '创建失败'), 'error')
  }
}

// 管理成员：输入逗号分隔的用户名
async function editMembers(group) {
  const current = group.member_ids.map(usernameOf).join(',')
  const input = await ui.prompt({
    title: '管理成员',
    label: '输入成员用户名，逗号分隔',
    defaultValue: current,
  })
  if (input === null) return
  const ids = input
    .split(',')
    .map((name) => name.trim())
    .filter(Boolean)
    .map((name) => users.value.find((item) => item.username === name)?.id)
    .filter(Boolean)
  try {
    await adminApi.updateGroup(group.id, { member_ids: ids })
    await load()
  } catch (error) {
    ui.toast(errorMessage(error, '保存成员失败'), 'error')
  }
}

// 删除组
async function removeGroup(group) {
  const confirmed = await ui.confirm({
    title: '删除用户组',
    message: `删除用户组“${group.name}”？`,
    confirmText: '删除',
    danger: true,
  })
  if (!confirmed) return
  try {
    await adminApi.removeGroup(group.id)
    await load()
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

onMounted(load)
</script>

<style scoped>
.btn-primary {
  padding: 6px 14px;
  border-radius: 6px;
  background: #2563eb;
  color: #fff;
  font-size: 13px;
}
</style>
