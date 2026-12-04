<template>
  <AuthShell>
    <h2 class="font-display text-2xl font-bold tracking-[-0.03em] text-[var(--ink)]">
      修改密码
    </h2>

    <form class="mt-7 space-y-4" @submit.prevent="submit">
      <div>
        <label for="old-password" class="text-xs font-medium tracking-[0.06em] text-[var(--ink-soft)]">
          原密码
        </label>
        <input
          id="old-password"
          v-model="oldPassword"
          type="password"
          required
          autocomplete="current-password"
          class="auth-input mt-1.5"
        />
      </div>

      <div>
        <label for="new-password" class="text-xs font-medium tracking-[0.06em] text-[var(--ink-soft)]">
          新密码
        </label>
        <input
          id="new-password"
          v-model="newPassword"
          type="password"
          required
          autocomplete="new-password"
          class="auth-input mt-1.5"
        />
        <div class="mt-2 flex gap-1" aria-hidden="true">
          <span
            v-for="index in 3"
            :key="index"
            class="h-1 flex-1 rounded-full transition-colors"
            :class="index <= strength ? 'bg-[var(--accent)]' : 'bg-[var(--line)]'"
          />
        </div>
      </div>

      <div>
        <label for="confirm-password" class="text-xs font-medium tracking-[0.06em] text-[var(--ink-soft)]">
          确认密码
        </label>
        <input
          id="confirm-password"
          v-model="confirmPassword"
          type="password"
          required
          autocomplete="new-password"
          class="auth-input mt-1.5"
        />
      </div>

      <p
        v-if="error"
        class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
        role="alert"
      >
        {{ error }}
      </p>
      <p
        v-if="success"
        class="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700"
        role="status"
      >
        {{ success }}
      </p>

      <button type="submit" :disabled="saving" class="auth-submit">
        <span v-if="saving">保存中</span>
        <span v-else>保存</span>
      </button>
    </form>
  </AuthShell>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import AuthShell from '../components/AuthShell.vue'
import client, { errorMessage } from '../api/client'

// 改密页：密码强度用三段指示，不写说明文字
const router = useRouter()
const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const saving = ref(false)
const error = ref('')
const success = ref('')

const strength = computed(() => {
  const value = newPassword.value
  let score = 0
  if (value.length >= 8) score += 1
  if (/[A-Za-z]/.test(value) && /\d/.test(value)) score += 1
  if (value.length >= 12) score += 1
  return score
})

// 提交改密，成功后清理登录态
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
    success.value = '密码已修改'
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

<style scoped>
.auth-input {
  display: block;
  width: 100%;
  height: 44px;
  padding: 0 14px;
  border: 1px solid var(--line-strong);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.9);
  color: var(--ink);
  font-size: 14px;
  transition: border-color var(--dur-fast) ease, box-shadow var(--dur-fast) ease;
}

.auth-input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 4px rgba(47, 124, 246, 0.14);
  outline: none;
}

.auth-submit {
  display: flex;
  width: 100%;
  height: 44px;
  align-items: center;
  justify-content: center;
  margin-top: 6px;
  border-radius: 10px;
  background: linear-gradient(135deg, var(--accent), var(--accent-strong));
  color: #fff;
  font-size: 14px;
  font-weight: 600;
  letter-spacing: 0.04em;
  box-shadow: 0 10px 22px rgba(47, 124, 246, 0.28);
  transition: transform var(--dur-fast) ease, box-shadow var(--dur-fast) ease;
}

.auth-submit:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 14px 26px rgba(47, 124, 246, 0.34);
}

.auth-submit:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}
</style>
