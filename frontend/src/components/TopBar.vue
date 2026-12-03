<template>
  <header class="h-14 shrink-0 border-b border-slate-200 bg-white flex items-center gap-4 px-4">
    <router-link to="/" class="font-bold text-primary-700">DS 资料库</router-link>

    <div class="flex-1 max-w-xl">
      <input
        v-model="keyword"
        class="w-full rounded-md border border-slate-200 px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary-200"
        placeholder="搜索分类、表格内容、文档正文…"
        @keyup.enter="submit"
      />
    </div>

    <NotificationBell />

    <div class="relative group">
      <button class="text-sm text-slate-600 hover:text-primary-700">
        {{ auth.user?.username }}
      </button>
      <div class="absolute right-0 top-full mt-2 w-40 rounded-md border border-slate-200 bg-white shadow-lg opacity-0 invisible group-hover:opacity-100 group-hover:visible">
        <router-link
          v-if="auth.isAdmin"
          to="/admin/users"
          class="block px-3 py-2 text-sm hover:bg-slate-50"
        >
          用户管理
        </router-link>
        <router-link
          v-if="auth.isAdmin"
          to="/admin/groups"
          class="block px-3 py-2 text-sm hover:bg-slate-50"
        >
          用户组
        </router-link>
        <router-link
          v-if="auth.isAdmin"
          to="/admin/audit"
          class="block px-3 py-2 text-sm hover:bg-slate-50"
        >
          审计日志
        </router-link>
        <router-link to="/recycle-bin" class="block px-3 py-2 text-sm hover:bg-slate-50">
          回收站
        </router-link>
        <router-link to="/change-password" class="block px-3 py-2 text-sm hover:bg-slate-50">
          修改密码
        </router-link>
        <button class="w-full text-left px-3 py-2 text-sm text-danger-600 hover:bg-slate-50" @click="logout">
          登出
        </button>
      </div>
    </div>
  </header>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../store/auth'
import NotificationBell from './NotificationBell.vue'

// 顶栏：搜索、通知、用户菜单
const router = useRouter()
const auth = useAuthStore()
const keyword = ref('')

// 提交搜索
function submit() {
  if (!keyword.value.trim()) return
  router.push({ name: 'search', query: { q: keyword.value.trim() } })
}

// 登出并回登录页
async function logout() {
  await auth.logout()
  router.push('/login')
}
</script>
