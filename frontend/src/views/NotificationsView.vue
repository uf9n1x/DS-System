<template>
  <div class="notifications">
    <PageHeader title="通知" :meta="`${unreadCount} 未读`">
      <template #actions>
        <button
          v-if="unreadCount"
          type="button"
          class="notifications__read-all"
          @click="store.markAllRead()"
        >
          全部已读
        </button>
      </template>
    </PageHeader>

    <SegmentedControl
      v-model="filter"
      label="通知筛选"
      :options="filterOptions"
    />

    <EmptyState v-if="!visibleItems.length" :text="filter === 'unread' ? '没有未读通知' : '暂无通知'" />
    <div v-else class="notifications__list">
      <button
        v-for="item in visibleItems"
        :key="item.id"
        type="button"
        class="notification"
        :class="{ 'is-unread': !item.is_read }"
        @click="open(item)"
      >
        <span class="notification__dot" aria-hidden="true" />
        <span class="notification__body">
          <span class="notification__title">{{ item.title }}</span>
          <span class="notification__content">{{ item.content }}</span>
        </span>
        <span class="notification__time">
          {{ formatTime(item.created_at) }}
          <span
            v-if="item.read_at"
            class="notification__read-at"
            :title="`已读于 ${formatTime(item.read_at)}`"
          >已读 {{ formatTime(item.read_at) }}</span>
        </span>
      </button>
    </div>

    <div v-if="pageCount > 1" class="notifications__pager">
      <button
        type="button"
        :disabled="store.page <= 1"
        @click="goPage(store.page - 1)"
      >
        上一页
      </button>
      <span>{{ store.page }} / {{ pageCount }}</span>
      <button
        type="button"
        :disabled="store.page >= pageCount"
        @click="goPage(store.page + 1)"
      >
        下一页
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useNotificationStore } from '../store/notification'
import PageHeader from '../components/PageHeader.vue'
import SegmentedControl from '../components/SegmentedControl.vue'
import EmptyState from '../components/EmptyState.vue'

// 通知中心：按未读/全部筛选，点击跳转并标记已读
const store = useNotificationStore()
const router = useRouter()
const filter = ref('all')

const unreadCount = computed(() => store.items.filter((item) => !item.is_read).length)
const pageCount = computed(() => (
  Math.max(1, Math.ceil(store.total / store.pageSize))
))
const filterOptions = computed(() => [
  { value: 'all', label: '全部', count: store.items.length },
  { value: 'unread', label: '未读', count: unreadCount.value },
])
const visibleItems = computed(() => (
  filter.value === 'unread'
    ? store.items.filter((item) => !item.is_read)
    : store.items
))

// 时间显示
function formatTime(value) {
  return value ? value.replace('T', ' ').slice(0, 16) : ''
}

// 打开通知链接并标记已读
async function open(item) {
  if (!item.is_read) await store.markRead(item.id)
  if (item.link) router.push(item.link)
}

onMounted(() => store.load())

// 翻页：未读筛选下同样保持筛选状态
function goPage(page) {
  store.goPage(page, filter.value === 'unread')
}
</script>

<style scoped>
.notifications {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.notifications__read-all {
  height: 36px;
  padding: 0 14px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.notifications__list {
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.7);
  overflow: hidden;
}

.notification {
  display: flex;
  width: 100%;
  align-items: flex-start;
  gap: var(--space-3);
  padding: var(--space-4);
  border-bottom: 1px solid var(--line);
  text-align: left;
}

.notification:last-child {
  border-bottom: 0;
}

.notification:hover {
  background: rgba(47, 124, 246, 0.03);
}

.notification__dot {
  width: 6px;
  height: 6px;
  margin-top: 8px;
  border-radius: 50%;
  background: transparent;
}

.notification.is-unread .notification__dot {
  background: var(--accent);
  box-shadow: 0 0 0 3px rgba(47, 124, 246, 0.14);
}

.notification__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.notification__title {
  font-size: var(--text-sm);
  color: var(--ink);
}

.notification.is-unread .notification__title {
  font-weight: 600;
}

.notification__content {
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.notification__time {
  flex-shrink: 0;
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--ink-faint);
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
}

.notification__read-at {
  font-size: 10px;
  color: var(--ink-faint);
  opacity: 0.75;
}

.notifications__pager {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-2);
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.notifications__pager button {
  height: 32px;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.notifications__pager button:disabled {
  opacity: 0.4;
}
</style>
