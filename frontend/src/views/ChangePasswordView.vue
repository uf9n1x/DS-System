<template>
  <div class="min-h-screen flex items-center justify-center py-12 px-4 bg-gradient-to-br from-slate-50 to-slate-100">
    <div class="w-full max-w-md space-y-6 bg-white rounded-lg shadow-xl p-8 border border-slate-200">
      <div class="text-center">
        <h2 class="text-2xl font-bold text-slate-900">修改密码</h2>
        <p class="mt-2 text-sm text-slate-600">
          首次登录或密码被重置后，请先设置新密码
        </p>
      </div>

      <form class="space-y-4" @submit.prevent="submit">
        <div>
          <label for="old-password" class="block text-sm font-medium text-slate-700">
            原密码
          </label>
          <input
            id="old-password"
            v-model="oldPassword"
            type="password"
            required
            class="mt-1 w-full rounded-lg border border-slate-300 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
          />
        </div>

        <div>
          <label for="new-password" class="block text-sm font-medium text-slate-700">
            新密码
          </label>
          <input
            id="new-password"
            v-model="newPassword"
            type="password"
            required
            class="mt-1 w-full rounded-lg border border-slate-300 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
          />
          <p class="mt-1 text-xs text-slate-500">
            至少 8 位，必须同时包含字母和数字
          </p>
        </div>

        <div>
          <label for="confirm-password" class="block text-sm font-medium text-slate-700">
            确认新密码
          </label>
          <input
            id="confirm-password"
            v-model="confirmPassword"
            type="password"
            required
            class="mt-1 w-full rounded-lg border border-slate-300 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
          />
        </div>

        <div
          v-if="error"
          class="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          {{ error }}
        </div>
        <div
          v-if="success"
          class="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700"
        >
          {{ success }}
        </div>

        <button
          type="submit"
          :disabled="saving"
          class="w-full rounded-lg bg-primary-600 px-4 py-3 text-sm font-medium text-white hover:bg-primary-700 disabled:opacity-70"
        >
          {{ saving ? '保存中…' : '保存并重新登录' }}
        </button>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import client, { errorMessage } from '../api/client'

// 首登改密页：提交成功后清理登录态并回登录页
const router = useRouter()
const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const saving = ref(false)
const error = ref('')
const success = ref('')

// 提交改密请求
async function submit() {
  error.value = ''
  success.value = ''
  if (newPassword.value !== confirmPassword.value) {
    error.value = '两次输入的新密码不一致'
    return
  }
  saving.value = true
  try {
    await client.post('/auth/change-password', {
      old_password: oldPassword.value,
      new_password: newPassword.value,
    })
    success.value = '密码已修改，请重新登录'
    localStorage.removeItem('token')
    localStorage.removeItem('user')
    setTimeout(() => router.push('/login'), 600)
  } catch (requestError) {
    error.value = errorMessage(requestError, '修改密码失败')
  } finally {
    saving.value = false
  }
}
</script>
