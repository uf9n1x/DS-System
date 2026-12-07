<template>
  <AuthShell>
    <h2 class="auth-title">
      注册
    </h2>

    <form class="mt-7 space-y-4" @submit.prevent="handleRegister">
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
          autocomplete="new-password"
          class="auth-input mt-1.5"
        />
      </div>

      <div>
        <label for="email" class="text-xs font-medium tracking-[0.06em] text-[var(--ink-soft)]">
          邮箱
        </label>
        <input
          id="email"
          v-model="email"
          name="email"
          type="email"
          autocomplete="email"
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
        <span v-if="isLoading">提交中</span>
        <span v-else>注册</span>
      </button>
    </form>

    <router-link
      to="/login"
      class="auth-link mt-6"
    >
      登录
    </router-link>
  </AuthShell>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import AuthShell from '../components/AuthShell.vue'
import { useAuthStore } from '../store/auth'
import { logError } from '../utils/log'

// 注册页：三个字段，无额外说明
const router = useRouter()
const authStore = useAuthStore()
const username = ref('')
const password = ref('')
const email = ref('')

const isLoading = computed(() => authStore.isLoading)
const error = computed(() => authStore.error)

// 注册成功后回登录页
async function handleRegister() {
  try {
    await authStore.register(username.value, password.value, email.value)
    router.push('/login')
  } catch (requestError) {
    logError('注册失败', requestError)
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
