<template>
  <div class="requests">
    <PageHeader title="访问申请" :meta="`${total} 条待审`" />

    <div v-if="loading" class="requests__skeleton" aria-hidden="true">
      <div v-for="index in 3" :key="index" class="requests__skeleton-row" />
    </div>
    <EmptyState v-else-if="!items.length" text="没有待审申请" />
    <div v-else class="requests__list">
      <article v-for="item in items" :key="item.id" class="request-card">
        <div class="request-card__head">
          <span class="request-card__user">{{ item.username || '—' }}</span>
          <span class="request-card__arrow" aria-hidden="true">→</span>
          <span class="request-card__node">{{ item.node_name || '已删除节点' }}</span>
          <span class="request-card__time">{{ formatTime(item.created_at) }}</span>
        </div>
        <p class="request-card__reason">{{ item.reason }}</p>
        <div class="request-card__actions">
          <button type="button" class="request-card__reject" @click="review(item, false)">
            驳回
          </button>
          <button type="button" class="request-card__approve" @click="review(item, true)">
            批准
          </button>
        </div>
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

// 访问申请审批：批准自动授予 view，驳回需填写意见
const items = ref([])
const total = ref(0)
const loading = ref(false)
const ui = useUiStore()

// 时间显示到分钟
function formatTime(value) {
  return value ? value.replace('T', ' ').slice(0, 16) : ''
}

// 加载待审申请
async function load() {
  loading.value = true
  try {
    const response = await adminApi.pendingRequests({ page: 1, page_size: 50 })
    items.value = response.data.requests
    total.value = response.data.total
  } catch (error) {
    ui.toast(errorMessage(error, '加载申请失败'), 'error')
  } finally {
    loading.value = false
  }
}

// 批准或驳回
async function review(item, approve) {
  let comment = ''
  if (!approve) {
    const value = await ui.prompt({
      title: '驳回申请',
      label: '驳回理由',
    })
    if (value === null) return
    comment = value
  }
  try {
    await adminApi.reviewRequest(item.id, { approve, comment })
    ui.toast(approve ? '已批准' : '已驳回', 'success')
    await load()
  } catch (error) {
    ui.toast(errorMessage(error, '审批失败'), 'error')
  }
}

onMounted(load)
</script>

<style scoped>
.requests {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.requests__list {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.request-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-4);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.72);
}

.request-card__head {
  display: flex;
  align-items: baseline;
  gap: var(--space-2);
}

.request-card__user {
  font-size: var(--text-sm);
  font-weight: 600;
  color: var(--ink);
}

.request-card__arrow {
  color: var(--ink-faint);
}

.request-card__node {
  flex: 1;
  overflow: hidden;
  font-size: var(--text-sm);
  color: var(--ink-soft);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.request-card__time {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--ink-faint);
}

.request-card__reason {
  font-size: var(--text-xs);
  line-height: 1.7;
  color: var(--ink-soft);
}

.request-card__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-2);
}

.request-card__approve,
.request-card__reject {
  height: 32px;
  padding: 0 14px;
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
}

.request-card__approve {
  background: var(--accent);
  color: #fff;
}

.request-card__reject {
  border: 1px solid var(--line-strong);
  color: var(--ink-soft);
}

.requests__skeleton {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.requests__skeleton-row {
  height: 96px;
  border-radius: var(--radius-md);
  background: linear-gradient(
    90deg,
    rgba(255, 255, 255, 0.35),
    rgba(255, 255, 255, 0.8),
    rgba(255, 255, 255, 0.35)
  );
  background-size: 200% 100%;
  animation: requests-shimmer 1.4s linear infinite;
}

@keyframes requests-shimmer {
  from { background-position: 200% 0; }
  to { background-position: -200% 0; }
}

@media (prefers-reduced-motion: reduce) {
  .requests__skeleton-row {
    animation: none;
  }
}
</style>
