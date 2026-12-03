<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <h1 class="text-xl font-semibold">用户管理</h1>
      <button class="btn-primary" @click="createUser">新建用户</button>
    </div>

    <div class="overflow-x-auto rounded-lg border border-slate-200 bg-white">
      <table class="min-w-full text-sm">
        <thead class="bg-slate-50 text-slate-500">
          <tr>
            <th class="px-3 py-2 text-left">用户名</th>
            <th class="px-3 py-2 text-left">邮箱</th>
            <th class="px-3 py-2 text-left">角色</th>
            <th class="px-3 py-2 text-left">状态</th>
            <th class="px-3 py-2 text-right">操作</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-100">
          <tr v-for="user in users" :key="user.id">
            <td class="px-3 py-2">{{ user.username }}</td>
            <td class="px-3 py-2 text-slate-500">{{ user.email || '-' }}</td>
            <td class="px-3 py-2">{{ user.role === 'admin' ? '管理员' : '普通用户' }}</td>
            <td class="px-3 py-2">{{ statusLabel(user.status) }}</td>
            <td class="px-3 py-2 text-right">
              <button v-if="user.status === 'pending'" class="text-xs text-success-600"
                      @click="setStatus(user, 'active')">通过</button>
              <button v-if="user.status === 'active'" class="ml-2 text-xs text-warning-600"
                      @click="setStatus(user, 'disabled')">停用</button>
              <button v-if="user.status === 'disabled'" class="ml-2 text-xs text-success-600"
                      @click="setStatus(user, 'active')">启用</button>
              <button class="ml-2 text-xs text-primary-600" @click="resetPassword(user)">重置密码</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { adminApi } from '../api/admin'
import { errorMessage } from '../api/client'
import { useUiStore } from '../store/ui'

// 用户管理：审核、停用/启用、重置密码
const users = ref([])
const ui = useUiStore()

// 状态中文
function statusLabel(status) {
  return { pending: '待审核', active: '正常', disabled: '已停用' }[status] || status
}

// 加载用户
async function load() {
  try {
    const response = await adminApi.users()
    users.value = response.data.users
  } catch (error) {
    ui.toast(errorMessage(error, '加载用户失败'), 'error')
  }
}

// 设置账号状态
async function setStatus(user, status) {
  try {
    await adminApi.updateUser(user.id, { status })
    await load()
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

// 重置密码并展示临时密码
async function resetPassword(user) {
  const confirmed = await ui.confirm({
    title: '重置密码',
    message: `重置 ${user.username} 的密码？`,
    confirmText: '重置',
    danger: true,
  })
  if (!confirmed) return
  try {
    const response = await adminApi.updateUser(user.id, { reset_password: true })
    await ui.confirm({
      title: '密码已重置',
      message: `临时密码：${response.data.temporary_password}\n请转告用户首次登录后修改。`,
      confirmText: '知道了',
      cancelText: '关闭',
    })
    await load()
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

// 新建用户
async function createUser() {
  const username = await ui.prompt({
    title: '新建用户',
    label: '用户名',
  })
  if (!username) return
  const password = await ui.prompt({
    title: '设置初始密码',
    label: '初始密码（至少 8 位，含字母与数字）',
  })
  if (!password) return
  try {
    await adminApi.createUser({ username, password })
    await load()
  } catch (error) {
    ui.toast(errorMessage(error, '创建失败'), 'error')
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
