<template>
  <div class="mine">
    <PageHeader title="我的申请" :meta="`${items.length} 条`" />

    <EmptyState v-if="!loading && !items.length" text="还没有提交过申请" />
    <div v-else class="mine__list">
      <article v-for="item in items" :key="item.id" class="mine-card">
        <div class="mine-card__head">
          <span class="mine-card__node">{{ item.node_name || '已删除节点' }}</span>
          <span class="mine-card__status" :class="`is-${item.status}`">
            {{ statusLabel(item.status) }}
          </span>
        </div>
        <p class="mine-card__reason">{{ item.reason }}</p>
        <p v-if="item.review_comment" class="mine-card__comment">
          {{ item.review_comment }}
        </p>
        <span class="mine-card__time">{{ formatTime(item.created_at) }}</span>
      </article>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { adminApi } from '../api/admin'
import { errorMessage } from '../api/client'
import { useUiStore } from '../store/ui'
import PageHeader from '../components/PageHeader.vue'
import EmptyState from '../components/EmptyState.vue'

// 我的申请：查看提交记录与审批结果
const items = ref([])
const loading = ref(false)
const ui = useUiStore()

// 状态中文
function statusLabel(status) {
  return {
    pending: '待审',
    approved: '已批准',
    rejected: '已驳回',
  }[status] || status
}

// 时间显示
function formatTime(value) {
  return value ? value.replace('T', ' ').slice(0, 16) : ''
}

// 加载我的申请
async function load() {
  loading.value = true
  try {
    const response = await adminApi.myRequests()
    items.value = response.data.requests
  } catch (error) {
    ui.toast(errorMessage(error, '加载申请失败'), 'error')
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.mine {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.mine__list {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.mine-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: var(--space-4);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.72);
}

.mine-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
}

.mine-card__node {
  font-size: var(--text-sm);
  font-weight: 600;
  color: var(--ink);
}

.mine-card__status {
  padding: 2px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
}

.mine-card__status.is-pending {
  background: rgba(245, 158, 11, 0.12);
  color: #b45309;
}

.mine-card__status.is-approved {
  background: rgba(15, 157, 118, 0.12);
  color: #0b7a5d;
}

.mine-card__status.is-rejected {
  background: rgba(229, 72, 77, 0.1);
  color: var(--danger);
}

.mine-card__reason {
  font-size: var(--text-xs);
  line-height: 1.7;
  color: var(--ink-soft);
}

.mine-card__comment {
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  background: rgba(47, 124, 246, 0.05);
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.mine-card__time {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--ink-faint);
}
</style>
