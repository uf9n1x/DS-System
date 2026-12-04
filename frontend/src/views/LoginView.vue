<template>
  <AuthShell>
    <h2 class="font-display text-2xl font-bold tracking-[-0.03em] text-[var(--ink)]">
      登录
    </h2>

    <p
      v-if="sessionExpired"
      class="mt-4 rounded-lg border border-[rgba(47,124,246,0.18)] bg-[var(--accent-soft)] px-3 py-2 text-xs text-[var(--accent-strong)]"
      role="status"
    >
      登录已失效，请重新登录
    </p>

    <form class="mt-7 space-y-4" @submit.prevent="handleLogin">
      <div>
        <label for="username" class="text-xs font-medium tracking-[0.06em] text-[var(--ink-soft)]">
          用户名
        </label>
        <input
          id="username"
          v-model="username"
          name="username"
          type="text"
          required
          autocomplete="username"
          class="auth-input mt-1.5"
        />
      </div>

      <div>
        <label for="password" class="text-xs font-medium tracking-[0.06em] text-[var(--ink-soft)]">
          密码
        </label>
        <input
          id="password"
          v-model="password"
          name="password"
          type="password"
          required
          autocomplete="current-password"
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

      <button type="submit" :disabled="isLoading" class="auth-submit">
        <span v-if="isLoading">登录中</span>
        <span v-else>登录</span>
      </button>
    </form>

    <router-link
      to="/register"
      class="mt-6 block text-center text-xs text-[var(--ink-soft)] transition-colors hover:text-[var(--accent)]"
    >
      注册
    </router-link>
  </AuthShell>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AuthShell from '../components/AuthShell.vue'
import { useAuthStore } from '../store/auth'
import { logError } from '../utils/log'

// 登录页：只保留两个字段与一个主动作
const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const username = ref('')
const password = ref('')

const isLoading = computed(() => authStore.isLoading)
const error = computed(() => authStore.error)
const sessionExpired = computed(() => route.query.reason === 'session-expired')

// 登录并处理首登改密
async function handleLogin() {
  try {
    await authStore.login(username.value, password.value)
    if (authStore.user?.must_change_password) {
      router.push({ name: 'changePassword' })
    } else {
      const next = typeof route.query.next === 'string' ? route.query.next : ''
      router.push(next.startsWith('/') ? next : '/')
    }
  } catch (requestError) {
    logError('登录失败', requestError)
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
