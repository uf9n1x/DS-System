<template>
  <div class="profile">
    <PageHeader title="个人设置" />

    <div class="profile__grid">
      <section class="profile-card" aria-labelledby="profile-info-title">
        <h2 id="profile-info-title" class="profile-card__title">账号资料</h2>

        <dl class="profile-facts">
          <div class="profile-fact">
            <dt>用户名</dt>
            <dd>{{ user?.username || '—' }}</dd>
          </div>
          <div class="profile-fact">
            <dt>角色</dt>
            <dd>{{ roleLabel }}</dd>
          </div>
          <div class="profile-fact">
            <dt>状态</dt>
            <dd>
              <span class="profile-status" :class="`is-${user?.status || 'unknown'}`">
                {{ statusLabel }}
              </span>
            </dd>
          </div>
          <div class="profile-fact">
            <dt>注册时间</dt>
            <dd class="profile-fact__mono">{{ formatTime(user?.created_at) }}</dd>
          </div>
        </dl>

        <form class="profile-email" @submit.prevent="saveEmail">
          <label for="profile-email" class="profile-email__label">邮箱</label>
          <div class="profile-email__row">
            <input
              id="profile-email"
              v-model="email"
              type="email"
              autocomplete="email"
              class="profile-email__input"
              placeholder="未填写"
            />
            <button
              type="submit"
              class="profile-email__save"
              data-test="save-email"
              :disabled="savingEmail"
            >
              保存邮箱
            </button>
          </div>
          <p v-if="emailError" class="profile-email__error" role="alert">
            {{ emailError }}
          </p>
        </form>
      </section>

      <section
        id="password"
        ref="passwordCard"
        class="profile-card"
        aria-labelledby="profile-password-title"
      >
        <h2 id="profile-password-title" class="profile-card__title">修改密码</h2>
        <PasswordForm @success="onPasswordSuccess" @cancel="onPasswordCancel" />
      </section>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../store/auth'
import { useUiStore } from '../store/ui'
import { errorMessage } from '../api/client'
import PageHeader from '../components/PageHeader.vue'
import PasswordForm from '../components/PasswordForm.vue'

// 个人页：只读资料 + 自助改邮箱 + 改密表单
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const email = ref(auth.user?.email || '')
const emailError = ref('')
const savingEmail = ref(false)
const passwordCard = ref(null)

const user = computed(() => auth.user)
const roleLabel = computed(() => (user.value?.role === 'admin' ? '管理员' : '普通用户'))
const statusLabel = computed(() => ({
  active: '正常',
  pending: '待审核',
  disabled: '停用',
}[user.value?.status] || '—'))

/**
 * 把 ISO 时间格式化为分钟级展示文本。
 *
 * @param {string} [value] ISO 时间字符串
 * @returns {string} 形如 2026-12-09 10:30
 */
function formatTime(value) {
  if (!value) return '—'
  return String(value).replace('T', ' ').slice(0, 16)
}

/**
 * 加载当前用户资料，补齐登录响应里没有的注册时间。
 *
 * @returns {Promise<void>}
 */
async function loadProfile() {
  try {
    const profile = await auth.getCurrentUser()
    email.value = profile?.email || ''
  } catch (error) {
    ui.toast(errorMessage(error, '加载个人资料失败'), 'error')
  }
}

/**
 * 保存邮箱并同步更新 auth store 与本地缓存。
 *
 * @returns {Promise<void>}
 */
async function saveEmail() {
  emailError.value = ''
  savingEmail.value = true
  try {
    const updated = await auth.updateProfile({ email: email.value })
    email.value = updated?.email || ''
    ui.toast('邮箱已保存', 'success')
  } catch (error) {
    emailError.value = errorMessage(error, '保存邮箱失败')
  } finally {
    savingEmail.value = false
  }
}

/**
 * 改密成功：清理登录态并回到登录页。
 *
 * @returns {Promise<void>}
 */
async function onPasswordSuccess() {
  await auth.logout()
  ui.toast('密码已修改，请重新登录', 'success')
  router.push('/login')
}

/**
 * 取消改密：表单自身已清空，这里只保持页面不跳转。
 *
 * @returns {void}
 */
function onPasswordCancel() {
  // 取消仅清空表单，不离开个人页
}

/**
 * 滚动到密码卡并聚焦原密码输入框。
 *
 * @returns {void}
 */
function focusPasswordSection() {
  passwordCard.value?.scrollIntoView?.({ block: 'start' })
  passwordCard.value?.querySelector('#old-password')?.focus()
}

onMounted(() => {
  // 先按 hash 定位并聚焦，资料请求并行进行，避免慢接口延迟锚点体验
  if (route.hash === '#password') {
    nextTick(focusPasswordSection)
  }
  loadProfile()
})
</script>

<style scoped>
.profile {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.profile__grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: var(--space-4);
  align-items: start;
}

.profile-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  min-width: 0;
  padding: var(--space-5);
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
}

.profile-card__title {
  font-size: var(--text-lg);
  font-weight: 600;
  color: var(--ink);
}

.profile-facts {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.profile-fact {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  min-height: 36px;
  border-bottom: 1px solid var(--rule);
  font-size: var(--text-sm);
}

.profile-fact:last-child {
  border-bottom: 0;
}

.profile-fact dt {
  color: var(--ink-soft);
}

.profile-fact dd {
  min-width: 0;
  overflow: hidden;
  color: var(--ink);
  text-align: right;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.profile-fact__mono {
  font-family: var(--font-mono);
  font-size: var(--text-xs);
}

.profile-status {
  display: inline-flex;
  height: 22px;
  align-items: center;
  padding: 0 8px;
  border-radius: var(--radius-xs);
  font-size: var(--text-2xs);
}

.profile-status.is-active {
  background: var(--success-soft);
  color: var(--success);
}

.profile-status.is-pending {
  background: var(--warning-soft);
  color: var(--warning-strong);
}

.profile-status.is-disabled {
  background: var(--danger-soft);
  color: var(--danger);
}

.profile-status.is-unknown {
  background: var(--paper-sunken);
  color: var(--ink-soft);
}

.profile-email {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding-top: var(--space-3);
  border-top: 1px solid var(--rule);
}

.profile-email__label {
  font-size: var(--text-xs);
  font-weight: 500;
  letter-spacing: 0.06em;
  color: var(--ink-soft);
}

.profile-email__row {
  display: flex;
  gap: var(--space-2);
}

.profile-email__input {
  min-width: 0;
  height: 44px;
  flex: 1;
  padding: 0 14px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  color: var(--ink);
  font-size: var(--text-sm);
  transition: border-color var(--dur-fast) ease;
}

.profile-email__input:focus {
  border-color: var(--accent);
}

.profile-email__save {
  min-height: 44px;
  padding: 0 18px;
  border-radius: var(--radius-sm);
  background: var(--accent);
  color: var(--paper-raised);
  font-size: var(--text-sm);
  font-weight: 500;
  white-space: nowrap;
  transition: background-color var(--dur-fast) ease;
}

.profile-email__save:hover:not(:disabled) {
  background: var(--accent-strong);
}

.profile-email__save:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.profile-email__error {
  padding: 8px 12px;
  border: 1px solid var(--danger-line);
  border-radius: var(--radius-sm);
  background: var(--danger-soft);
  font-size: var(--text-xs);
  color: var(--danger);
}

@media (max-width: 1023px) {
  .profile__grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 480px) {
  .profile-card {
    padding: var(--space-4);
  }

  .profile-email__row {
    flex-direction: column;
  }

  .profile-email__save {
    width: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  .profile-email__input,
  .profile-email__save {
    transition: none;
  }
}
</style>
