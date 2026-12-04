<template>
  <header
    class="glass-panel--strong sticky top-0 z-30 flex h-[var(--topbar-height)] shrink-0 items-center gap-3 px-4 sm:gap-5 sm:px-6"
  >
    <router-link
      to="/"
      class="flex shrink-0 items-center gap-2 rounded-lg px-1 py-1"
      aria-label="返回资料库首页"
    >
      <span
        class="grid h-8 w-8 place-items-center rounded-[10px] bg-gradient-to-br from-[var(--accent)] to-[#5aa2ff] text-sm font-bold text-white shadow-[0_6px_16px_rgba(47,124,246,0.35)]"
      >
        DS
      </span>
      <span
        class="font-display hidden text-[17px] font-bold tracking-[-0.03em] text-[var(--ink)] sm:block"
      >
        DS 资料库
      </span>
    </router-link>

    <form class="min-w-0 flex-1" role="search" @submit.prevent="submit">
      <label class="sr-only" for="global-search">搜索</label>
      <div class="relative mx-auto max-w-xl">
        <svg
          class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--ink-faint)]"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
          aria-hidden="true"
        >
          <path
            stroke-linecap="round"
            stroke-linejoin="round"
            stroke-width="2"
            d="M21 21l-4.35-4.35M17 10.5a6.5 6.5 0 11-13 0 6.5 6.5 0 0113 0z"
          />
        </svg>
        <input
          id="global-search"
          v-model="keyword"
          class="h-10 w-full rounded-full border border-[var(--line)] bg-white/70 pl-9 pr-4 text-sm text-[var(--ink)] placeholder:text-[var(--ink-faint)] transition focus:border-[var(--accent)] focus:bg-white focus:outline-none focus:ring-4 focus:ring-[rgba(47,124,246,0.14)]"
          placeholder="搜索分类、表格内容、文档正文…"
        />
      </div>
    </form>

    <div class="flex shrink-0 items-center gap-1">
      <NotificationBell />

      <div ref="menuRoot" class="relative">
        <button
          type="button"
          class="flex h-10 items-center gap-2 rounded-full px-2.5 text-sm text-[var(--ink-soft)] transition-colors hover:bg-white/70 hover:text-[var(--accent)]"
          :aria-expanded="menuOpen"
          aria-haspopup="menu"
          @click="menuOpen = !menuOpen"
          @keydown.esc="menuOpen = false"
        >
          <span
            class="grid h-7 w-7 place-items-center rounded-full bg-[var(--accent-soft)] text-xs font-semibold text-[var(--accent-strong)]"
          >
            {{ initials }}
          </span>
          <span class="hidden max-w-[8rem] truncate sm:block">{{ auth.user?.username }}</span>
        </button>
        <div
          v-if="menuOpen"
          class="glass-panel absolute right-0 top-full mt-2 w-48 overflow-hidden p-1.5"
          role="menu"
          @keydown.esc="menuOpen = false"
        >
          <router-link
            v-if="auth.isAdmin"
            to="/admin/users"
            class="block rounded-lg px-3 py-2 text-sm text-[var(--ink)] transition-colors hover:bg-white/80"
            role="menuitem"
            @click="menuOpen = false"
          >
            用户管理
          </router-link>
          <router-link
            v-if="auth.isAdmin"
            to="/admin/groups"
            class="block rounded-lg px-3 py-2 text-sm text-[var(--ink)] transition-colors hover:bg-white/80"
            role="menuitem"
            @click="menuOpen = false"
          >
            用户组
          </router-link>
          <router-link
            v-if="auth.isAdmin"
            to="/admin/audit"
            class="block rounded-lg px-3 py-2 text-sm text-[var(--ink)] transition-colors hover:bg-white/80"
            role="menuitem"
            @click="menuOpen = false"
          >
            审计日志
          </router-link>
          <router-link
            v-if="auth.isAdmin"
            to="/admin/requests"
            class="block rounded-lg px-3 py-2 text-sm text-[var(--ink)] transition-colors hover:bg-white/80"
            role="menuitem"
            @click="menuOpen = false"
          >
            访问申请
          </router-link>
          <router-link
            to="/recycle-bin"
            class="block rounded-lg px-3 py-2 text-sm text-[var(--ink)] transition-colors hover:bg-white/80"
            role="menuitem"
            @click="menuOpen = false"
          >
            回收站
          </router-link>
          <router-link
            to="/my-requests"
            class="block rounded-lg px-3 py-2 text-sm text-[var(--ink)] transition-colors hover:bg-white/80"
            role="menuitem"
            @click="menuOpen = false"
          >
            我的申请
          </router-link>
          <router-link
            to="/change-password"
            class="block rounded-lg px-3 py-2 text-sm text-[var(--ink)] transition-colors hover:bg-white/80"
            role="menuitem"
            @click="menuOpen = false"
          >
            修改密码
          </router-link>
          <div class="glass-divider my-1" />
          <button
            type="button"
            class="w-full rounded-lg px-3 py-2 text-left text-sm text-[var(--danger)] transition-colors hover:bg-red-50"
            role="menuitem"
            @click="logout"
          >
            登出
          </button>
        </div>
      </div>
    </div>
  </header>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../store/auth'
import NotificationBell from './NotificationBell.vue'

// 顶栏：搜索、通知、用户菜单
const router = useRouter()
const auth = useAuthStore()
const keyword = ref('')
const menuOpen = ref(false)
const menuRoot = ref(null)

const initials = computed(() => (auth.user?.username || '?').slice(0, 1).toUpperCase())

// 点击菜单外部时关闭
function onDocumentClick(event) {
  if (menuRoot.value && !menuRoot.value.contains(event.target)) {
    menuOpen.value = false
  }
}

onMounted(() => document.addEventListener('click', onDocumentClick))
onBeforeUnmount(() => document.removeEventListener('click', onDocumentClick))

// 提交搜索
function submit() {
  if (!keyword.value.trim()) return
  router.push({ name: 'search', query: { q: keyword.value.trim() } })
}

// 登出并回登录页
async function logout() {
  menuOpen.value = false
  await auth.logout()
  router.push('/login')
}
</script>
