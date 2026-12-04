<template>
  <div class="groups">
    <PageHeader title="用户组" :meta="`${groups.length} 组`">
      <template #actions>
        <button type="button" class="button pressable button--primary" @click="createGroup">新建用户组</button>
      </template>
    </PageHeader>

    <EmptyState v-if="!groups.length" text="还没有用户组" />
    <div v-else class="groups__grid">
      <article v-for="group in groups" :key="group.id" class="group-card hover-lift">
        <header class="group-card__head">
          <h2 class="group-card__name">{{ group.name }}</h2>
          <span class="group-card__count">{{ group.member_count }} 人</span>
        </header>
        <p class="group-card__desc">{{ group.description || '—' }}</p>
        <div class="group-card__members">
          <span
            v-for="memberId in group.member_ids.slice(0, 6)"
            :key="memberId"
            class="group-card__member"
          >
            {{ usernameOf(memberId) }}
          </span>
          <span v-if="group.member_ids.length > 6" class="group-card__more">
            +{{ group.member_ids.length - 6 }}
          </span>
        </div>
        <footer class="group-card__foot">
          <button type="button" @click="openMembers(group)">成员</button>
          <button type="button" class="is-danger" @click="removeGroup(group)">删除</button>
        </footer>
      </article>
    </div>

    <MemberTransfer
      v-model="draftMembers"
      :visible="transferVisible"
      :users="users"
      @close="transferVisible = false"
      @save="saveMembers"
    />
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { adminApi } from '../api/admin'
import { errorMessage } from '../api/client'
import { useUiStore } from '../store/ui'
import PageHeader from '../components/PageHeader.vue'
import EmptyState from '../components/EmptyState.vue'
import MemberTransfer from '../components/MemberTransfer.vue'

// 用户组管理：建组、穿梭框管理成员、删除
const groups = ref([])
const users = ref([])
const ui = useUiStore()
const transferVisible = ref(false)
const draftMembers = ref([])
const editingGroup = ref(null)

// 用户名映射
function usernameOf(userId) {
  return users.value.find((item) => item.id === userId)?.username || userId
}

// 加载组与用户
async function load() {
  try {
    const [groupResponse, userResponse] = await Promise.all([
      adminApi.groups(),
      adminApi.users(),
    ])
    groups.value = groupResponse.data.groups
    users.value = userResponse.data.users
  } catch (error) {
    ui.toast(errorMessage(error, '加载用户组失败'), 'error')
  }
}

// 新建组
async function createGroup() {
  const name = await ui.prompt({
    title: '新建用户组',
    label: '组名',
  })
  if (!name) return
  const description = await ui.prompt({
    title: '组说明',
    label: '说明',
  }) || ''
  try {
    await adminApi.createGroup({ name, description })
    await load()
  } catch (error) {
    ui.toast(errorMessage(error, '创建失败'), 'error')
  }
}

// 打开成员穿梭框
function openMembers(group) {
  editingGroup.value = group
  draftMembers.value = [...group.member_ids]
  transferVisible.value = true
}

// 保存成员
async function saveMembers(ids) {
  try {
    await adminApi.updateGroup(editingGroup.value.id, { member_ids: ids })
    await load()
    ui.toast('成员已更新', 'success')
  } catch (error) {
    ui.toast(errorMessage(error, '保存成员失败'), 'error')
  }
}

// 删除组
async function removeGroup(group) {
  const confirmed = await ui.confirm({
    title: '删除用户组',
    message: `删除“${group.name}”？`,
    confirmText: '删除',
    danger: true,
  })
  if (!confirmed) return
  try {
    await adminApi.removeGroup(group.id)
    await load()
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

onMounted(load)
</script>

<style scoped>
.groups {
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

.groups__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: var(--space-3);
}

.group-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-4);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.72);
  transition:
    transform var(--dur-fast) var(--ease-out),
    box-shadow var(--dur-fast) var(--ease-out);
}

.group-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-2);
}

.group-card__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-2);
}

.group-card__name {
  overflow: hidden;
  font-size: var(--text-base);
  font-weight: 600;
  color: var(--ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.group-card__count {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.group-card__desc {
  min-height: 20px;
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.group-card__members {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.group-card__member {
  padding: 2px 8px;
  border-radius: var(--radius-pill);
  background: rgba(91, 114, 144, 0.08);
  font-size: 10px;
  color: var(--ink-soft);
}

.group-card__more {
  padding: 2px 6px;
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--ink-faint);
}

.group-card__foot {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-2);
  padding-top: var(--space-2);
  border-top: 1px solid var(--line);
}

.group-card__foot button {
  padding: 4px 8px;
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--accent);
}

.group-card__foot button:hover {
  background: var(--accent-soft);
}

.group-card__foot button.is-danger {
  color: var(--danger);
}
</style>
