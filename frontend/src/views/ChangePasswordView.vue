<template>
  <AuthShell>
    <h2 class="auth-title">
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
        class="auth-error"
        role="alert"
      >
        {{ error }}
      </p>
      <p
        v-if="success"
        class="auth-success"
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
.auth-title {
  font-family: var(--font-display);
  font-size: var(--text-2xl);
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--ink);
}

.auth-input {
  display: block;
  width: 100%;
  height: 40px;
  padding: 0 14px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  color: var(--ink);
  font-size: 14px;
  transition: border-color var(--dur-fast) ease, box-shadow var(--dur-fast) ease;
}

.auth-input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
  outline: none;
}

.auth-submit {
  display: flex;
  width: 100%;
  height: 40px;
  align-items: center;
  justify-content: center;
  margin-top: 6px;
  border-radius: var(--radius-sm);
  background: var(--accent);
  color: var(--paper-raised);
  font-size: 14px;
  font-weight: 500;
  letter-spacing: 0.02em;
  transition: background-color var(--dur-fast) ease;
}

.auth-submit:hover:not(:disabled) {
  background: var(--accent-strong);
}

.auth-submit:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.auth-error {
  padding: 8px 12px;
  border: 1px solid var(--danger-line);
  border-radius: var(--radius-sm);
  background: var(--danger-soft);
  font-size: var(--text-xs);
  color: var(--danger);
}

.auth-success {
  padding: 8px 12px;
  border: 1px solid var(--success-line);
  border-radius: var(--radius-sm);
  background: var(--success-soft);
  font-size: var(--text-xs);
  color: var(--success);
}
</style>
