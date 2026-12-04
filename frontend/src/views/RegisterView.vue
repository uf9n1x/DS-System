<template>
  <AuthShell>
    <h2 class="font-display text-2xl font-bold tracking-[-0.03em] text-[var(--ink)]">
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
        class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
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
      class="mt-6 block text-center text-xs text-[var(--ink-soft)] transition-colors hover:text-[var(--accent)]"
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
