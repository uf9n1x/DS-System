<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <h1 class="text-xl font-semibold">通知</h1>
      <button class="text-sm text-primary-600" @click="store.markAllRead()">全部已读</button>
    </div>
    <EmptyState v-if="!store.items.length" text="暂无通知" />
    <div v-else class="divide-y divide-slate-100 rounded-lg border border-slate-200 bg-white">
      <button
        v-for="item in store.items"
        :key="item.id"
        class="block w-full px-4 py-3 text-left hover:bg-slate-50"
        :class="{ 'bg-primary-50/40': !item.is_read }"
        @click="open(item)"
      >
        <div class="flex items-center gap-2">
          <span class="text-sm text-slate-800">{{ item.title }}</span>
          <span v-if="!item.is_read" class="h-2 w-2 rounded-full bg-danger-500"></span>
        </div>
        <p class="mt-1 text-xs text-slate-500">{{ item.content }}</p>
        <p class="mt-1 text-[11px] text-slate-400">{{ item.created_at?.slice(0, 16) }}</p>
      </button>
    </div>
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useNotificationStore } from '../store/notification'
import EmptyState from '../components/EmptyState.vue'

// 通知页：展示通知并支持跳转
const store = useNotificationStore()
const router = useRouter()

// 打开通知链接并标记已读
async function open(item) {
  if (!item.is_read) await store.markRead(item.id)
  if (item.link) router.push(item.link)
}

onMounted(() => store.load())
</script>
