<template>
  <div class="admin">
    <PageHeader title="用户管理" :meta="`${users.length} 人`">
      <template #actions>
        <button type="button" class="button pressable button--primary" @click="createUser">新建用户</button>
      </template>
    </PageHeader>

    <div class="admin__filters">
      <SegmentedControl
        v-model="filter"
        label="用户状态"
        :options="filterOptions"
      />
    </div>

    <div v-if="loading" class="admin__skeleton" aria-hidden="true">
      <div v-for="index in 5" :key="index" class="admin__skeleton-row" />
    </div>
    <EmptyState v-else-if="!filteredUsers.length" text="没有匹配的用户" />
    <div v-else class="admin__list">
      <div v-for="user in filteredUsers" :key="user.id" class="user-row row-hover">
        <span class="user-row__avatar">{{ user.username.slice(0, 1).toUpperCase() }}</span>
        <div class="user-row__main">
          <span class="user-row__name">{{ user.username }}</span>
          <span class="user-row__email">{{ user.email || '—' }}</span>
        </div>
        <span class="user-row__role">{{ user.role === 'admin' ? '管理员' : '普通用户' }}</span>
        <StatusPill :status="user.status" />
        <div class="user-row__actions">
          <button v-if="user.status === 'pending'" type="button" @click="setStatus(user, 'active')">
            通过
          </button>
          <button v-if="user.status === 'active'" type="button" @click="setStatus(user, 'disabled')">
            停用
          </button>
          <button v-if="user.status === 'disabled'" type="button" @click="setStatus(user, 'active')">
            启用
          </button>
          <button type="button" @click="resetPassword(user)">重置密码</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { adminApi } from '../api/admin'
import { errorMessage } from '../api/client'
import { useUiStore } from '../store/ui'
import PageHeader from '../components/PageHeader.vue'
import SegmentedControl from '../components/SegmentedControl.vue'
import StatusPill from '../components/StatusPill.vue'
import EmptyState from '../components/EmptyState.vue'

// 用户管理：审核、停用/启用、重置密码
const users = ref([])
const loading = ref(false)
const filter = ref('all')
const ui = useUiStore()

const filterOptions = computed(() => [
  { value: 'all', label: '全部', count: users.value.length },
  { value: 'pending', label: '待审核', count: users.value.filter((item) => item.status === 'pending').length },
  { value: 'active', label: '正常', count: users.value.filter((item) => item.status === 'active').length },
  { value: 'disabled', label: '停用', count: users.value.filter((item) => item.status === 'disabled').length },
])
const filteredUsers = computed(() => (
  filter.value === 'all'
    ? users.value
    : users.value.filter((user) => user.status === filter.value)
))

// 加载用户
async function load() {
  loading.value = true
  try {
    const response = await adminApi.users()
    users.value = response.data.users
  } catch (error) {
    ui.toast(errorMessage(error, '加载用户失败'), 'error')
  } finally {
    loading.value = false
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
    ui.toast(`临时密码：${response.data.temporary_password}`, 'success', 0)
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
    title: '设置密码',
    label: '初始密码',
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
.admin {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.button {
  height: 40px;
  padding: 0 16px;
  border-radius: var(--radius-sm);
  font-size: var(--text-sm);
  font-weight: 500;
}

.button--primary {
  background: var(--accent);
  color: #fff;
  box-shadow: 0 8px 18px rgba(47, 124, 246, 0.24);
}

.button--primary:hover {
  background: var(--accent-strong);
}

.admin__list {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.7);
  overflow: hidden;
}

.user-row {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  min-height: 60px;
  padding: 0 var(--space-4);
  border-bottom: 1px solid var(--line);
}

.user-row:last-child {
  border-bottom: 0;
}

.user-row:hover {
  background: rgba(47, 124, 246, 0.03);
}

.user-row__avatar {
  display: grid;
  width: 32px;
  height: 32px;
  place-items: center;
  border-radius: 50%;
  background: var(--accent-soft);
  font-size: var(--text-xs);
  font-weight: 600;
  color: var(--accent-strong);
}

.user-row__main {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.user-row__name {
  font-size: var(--text-sm);
  color: var(--ink);
}

.user-row__email {
  overflow: hidden;
  font-size: 11px;
  color: var(--ink-faint);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-row__role {
  width: 80px;
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.user-row__actions {
  display: flex;
  gap: var(--space-1);
  min-width: 150px;
  justify-content: flex-end;
  opacity: 0;
  transition: opacity var(--dur-fast) ease;
}

.user-row:hover .user-row__actions,
.user-row__actions:focus-within {
  opacity: 1;
}

.user-row__actions button {
  padding: 4px 8px;
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--accent);
}

.user-row__actions button:hover {
  background: var(--accent-soft);
}

.admin__skeleton {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.admin__skeleton-row {
  height: 60px;
  border-radius: var(--radius-sm);
  background: linear-gradient(
    90deg,
    rgba(255, 255, 255, 0.35),
    rgba(255, 255, 255, 0.8),
    rgba(255, 255, 255, 0.35)
  );
  background-size: 200% 100%;
  animation: admin-shimmer 1.4s linear infinite;
}

@keyframes admin-shimmer {
  from { background-position: 200% 0; }
  to { background-position: -200% 0; }
}

@media (prefers-reduced-motion: reduce) {
  .admin__skeleton-row {
    animation: none;
  }
}

@media (max-width: 767px) {
  .user-row {
    display: grid;
    grid-template-columns: 32px minmax(0, 1fr) auto;
    grid-template-areas:
      'avatar name status'
      'avatar email actions';
    gap: 4px var(--space-3);
    min-height: 72px;
    padding: var(--space-3) var(--space-4);
    align-items: center;
  }

  .user-row__avatar {
    grid-area: avatar;
  }

  .user-row__main {
    display: contents;
  }

  .user-row__name {
    grid-area: name;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .user-row__email {
    grid-area: email;
    min-width: 0;
  }

  .user-row__role {
    display: none;
  }

  .user-row :deep(.status-pill) {
    grid-area: status;
    justify-self: end;
  }

  .user-row__actions {
    grid-area: actions;
    min-width: 0;
    opacity: 1;
    flex-wrap: wrap;
    justify-content: flex-end;
  }
}
</style>
