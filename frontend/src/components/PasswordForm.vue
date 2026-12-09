<template>
  <form class="password-form" @submit.prevent="submit">
    <div class="password-form__field">
      <label for="old-password" class="password-form__label">原密码</label>
      <input
        id="old-password"
        v-model="oldPassword"
        type="password"
        required
        autocomplete="current-password"
        class="password-form__input"
      />
    </div>

    <div class="password-form__field">
      <label for="new-password" class="password-form__label">新密码</label>
      <input
        id="new-password"
        v-model="newPassword"
        type="password"
        required
        autocomplete="new-password"
        class="password-form__input"
      />
      <div class="password-form__strength" aria-hidden="true">
        <span
          v-for="index in 3"
          :key="index"
          class="password-form__strength-bar"
          :class="{ 'is-active': index <= strength }"
        />
      </div>
    </div>

    <div class="password-form__field">
      <label for="confirm-password" class="password-form__label">确认密码</label>
      <input
        id="confirm-password"
        v-model="confirmPassword"
        type="password"
        required
        autocomplete="new-password"
        class="password-form__input"
      />
    </div>

    <p v-if="error" class="password-form__error" role="alert">
      {{ error }}
    </p>

    <div class="password-form__actions">
      <button type="submit" class="password-form__button password-form__button--primary" :disabled="saving">
        保存
      </button>
      <button
        type="button"
        class="password-form__button password-form__button--ghost"
        :disabled="saving"
        @click="cancel"
      >
        取消
      </button>
    </div>
  </form>
</template>

<script setup>
import { computed, ref } from 'vue'
import client, { errorMessage } from '../api/client'

// 密码表单：从原改密页抽出，成功只通知父组件，由父组件处理登录态
const emit = defineEmits(['success', 'cancel'])

const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const saving = ref(false)
const error = ref('')

const strength = computed(() => {
  const value = newPassword.value
  let score = 0
  if (value.length >= 8) score += 1
  if (/[A-Za-z]/.test(value) && /\d/.test(value)) score += 1
  if (value.length >= 12) score += 1
  return score
})

/**
 * 清空全部输入与错误提示。
 *
 * @returns {void}
 */
function reset() {
  oldPassword.value = ''
  newPassword.value = ''
  confirmPassword.value = ''
  error.value = ''
}

/**
 * 取消修改：清空表单并通知父组件，不触发跳转。
 *
 * @returns {void}
 */
function cancel() {
  reset()
  emit('cancel')
}

/**
 * 提交改密请求，成功后清空表单并 emit success。
 *
 * @returns {Promise<void>}
 */
async function submit() {
  error.value = ''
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
    reset()
    emit('success')
  } catch (requestError) {
    error.value = errorMessage(requestError, '修改密码失败')
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.password-form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.password-form__field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.password-form__label {
  font-size: var(--text-xs);
  font-weight: 500;
  letter-spacing: 0.06em;
  color: var(--ink-soft);
}

.password-form__input {
  width: 100%;
  height: 44px;
  padding: 0 14px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  color: var(--ink);
  font-size: var(--text-sm);
  transition: border-color var(--dur-fast) ease;
}

.password-form__input:focus {
  border-color: var(--accent);
}

.password-form__strength {
  display: flex;
  gap: var(--space-1);
}

.password-form__strength-bar {
  height: 4px;
  flex: 1;
  border-radius: var(--radius-pill);
  background: var(--line);
  transition: background-color var(--dur-fast) ease;
}

.password-form__strength-bar.is-active {
  background: var(--accent);
}

.password-form__error {
  padding: 8px 12px;
  border: 1px solid var(--danger-line);
  border-radius: var(--radius-sm);
  background: var(--danger-soft);
  font-size: var(--text-xs);
  color: var(--danger);
}

.password-form__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.password-form__button {
  min-height: 44px;
  padding: 0 20px;
  border-radius: var(--radius-sm);
  font-size: var(--text-sm);
  font-weight: 500;
  transition:
    background-color var(--dur-fast) ease,
    color var(--dur-fast) ease,
    border-color var(--dur-fast) ease;
}

.password-form__button:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.password-form__button--primary {
  background: var(--accent);
  color: var(--paper-raised);
}

.password-form__button--primary:hover:not(:disabled) {
  background: var(--accent-strong);
}

.password-form__button--ghost {
  border: 1px solid var(--rule);
  background: var(--paper-raised);
  color: var(--ink-soft);
}

.password-form__button--ghost:hover:not(:disabled) {
  border-color: var(--rule-strong);
  color: var(--ink);
}

@media (prefers-reduced-motion: reduce) {
  .password-form__input,
  .password-form__strength-bar,
  .password-form__button {
    transition: none;
  }
}
</style>
