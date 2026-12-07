<template>
  <router-link
    to="/notifications"
    class="relative grid h-10 w-10 place-items-center rounded-[6px] text-[var(--ink-soft)] transition-colors hover:bg-[var(--accent-soft)] hover:text-[var(--accent)]"
    aria-label="通知"
  >
    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
        d="M15 17h5l-1.4-1.4A2 2 0 0118 14.2V11a6 6 0 10-12 0v3.2a2 2 0 01-.6 1.4L4 17h5m6 0a3 3 0 11-6 0" />
    </svg>
    <span
      v-if="unread > 0"
      class="absolute -top-0.5 -right-0.5 min-w-4 h-4 rounded-full bg-[var(--accent)] px-1 text-center font-mono text-[10px] leading-4 text-[var(--paper-raised)]"
    >
      {{ unread > 99 ? '99+' : unread }}
    </span>
  </router-link>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useNotificationStore } from '../store/notification'

// 通知铃铛：显示未读数并跳转通知页
const store = useNotificationStore()
const unread = computed(() => store.unread)
onMounted(() => {
  store.load().catch(() => {})
})
</script>
