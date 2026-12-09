<template>
  <AuthShell>
    <h2 class="auth-title">
      登录
    </h2>

    <p
      v-if="sessionExpired"
      class="auth-note mt-4"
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
        class="auth-error"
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
      class="auth-link mt-6"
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
      router.push({ name: 'profile', hash: '#password' })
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

.auth-note {
  padding: 8px 12px;
  border: 1px solid var(--accent-line);
  border-radius: var(--radius-sm);
  background: var(--accent-soft);
  font-size: var(--text-xs);
  color: var(--accent-strong);
}

.auth-error {
  padding: 8px 12px;
  border: 1px solid var(--danger-line);
  border-radius: var(--radius-sm);
  background: var(--danger-soft);
  font-size: var(--text-xs);
  color: var(--danger);
}

.auth-link {
  display: block;
  text-align: center;
  font-size: var(--text-xs);
  color: var(--ink-soft);
  transition: color var(--dur-fast) ease;
}

.auth-link:hover {
  color: var(--accent);
}
</style>
