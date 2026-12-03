<template>
  <button class="relative text-slate-500 hover:text-primary-700" @click="toggle">
    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
        d="M15 17h5l-1.4-1.4A2 2 0 0118 14.2V11a6 6 0 10-12 0v3.2a2 2 0 01-.6 1.4L4 17h5m6 0a3 3 0 11-6 0" />
    </svg>
    <span
      v-if="unread > 0"
      class="absolute -top-1 -right-1 min-w-4 h-4 rounded-full bg-danger-500 text-white text-[10px] leading-4 text-center px-1"
    >
      {{ unread > 99 ? '99+' : unread }}
    </span>
  </button>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import client from '../api/client'

// 通知铃铛：显示未读数并跳转通知页
const router = useRouter()
const unread = ref(0)

// 拉取未读数
async function refresh() {
  try {
    const response = await client.get('/notifications', { params: { page_size: 1 } })
    unread.value = response.data.unread
  } catch (error) {
    unread.value = 0
  }
}

// 打开通知页
function toggle() {
  router.push({ name: 'notifications' })
}

onMounted(refresh)
</script>
