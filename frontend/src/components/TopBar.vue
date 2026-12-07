<template>
  <header
    class="topbar sticky top-0 z-30 flex h-[var(--topbar-height)] shrink-0 items-center gap-3 border-b border-[var(--rule)] px-4 sm:gap-5 sm:px-6"
  >
    <router-link
      to="/"
      class="flex shrink-0 items-center gap-2.5 rounded-[3px] px-1 py-1"
      aria-label="返回资料库首页"
    >
      <span class="brand-mark" aria-hidden="true">DS</span>
      <span
        class="font-display hidden text-[17px] font-semibold tracking-[-0.01em] text-[var(--ink)] sm:block"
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
          class="topbar-search"
          placeholder="搜索分类、表格内容、文档正文…"
        />
      </div>
    </form>

    <div class="flex shrink-0 items-center gap-1">
      <NotificationBell />

      <div ref="menuRoot" class="relative">
        <button
          type="button"
          class="flex h-10 items-center gap-2 rounded-[6px] px-2.5 text-sm text-[var(--ink-soft)] transition-colors hover:bg-[var(--accent-soft)] hover:text-[var(--accent)]"
          :aria-expanded="menuOpen"
          aria-haspopup="menu"
          @click="menuOpen = !menuOpen"
          @keydown.esc="menuOpen = false"
        >
          <span
            class="grid h-7 w-7 place-items-center rounded-full bg-[var(--accent-soft)] font-mono text-xs font-semibold text-[var(--accent-strong)]"
          >
            {{ initials }}
          </span>
          <span class="hidden max-w-[8rem] truncate sm:block">{{ auth.user?.username }}</span>
        </button>
        <div
          v-if="menuOpen"
          class="topbar-menu absolute right-0 top-full mt-2 w-48 overflow-hidden rounded-[6px] border border-[var(--rule)] p-1.5"
          role="menu"
          @keydown.esc="menuOpen = false"
        >
          <router-link
            v-if="auth.isAdmin"
            to="/admin/users"
            class="topbar-menu__item"
            role="menuitem"
            @click="menuOpen = false"
          >
            用户管理
          </router-link>
          <router-link
            v-if="auth.isAdmin"
            to="/admin/groups"
            class="topbar-menu__item"
            role="menuitem"
            @click="menuOpen = false"
          >
            用户组
          </router-link>
          <router-link
            v-if="auth.isAdmin"
            to="/admin/audit"
            class="topbar-menu__item"
            role="menuitem"
            @click="menuOpen = false"
          >
            审计日志
          </router-link>
          <router-link
            v-if="auth.isAdmin"
            to="/admin/requests"
            class="topbar-menu__item"
            role="menuitem"
            @click="menuOpen = false"
          >
            访问申请
          </router-link>
          <router-link
            to="/recycle-bin"
            class="topbar-menu__item"
            role="menuitem"
            @click="menuOpen = false"
          >
            回收站
          </router-link>
          <router-link
            to="/my-requests"
            class="topbar-menu__item"
            role="menuitem"
            @click="menuOpen = false"
          >
            我的申请
          </router-link>
          <router-link
            to="/change-password"
            class="topbar-menu__item"
            role="menuitem"
            @click="menuOpen = false"
          >
            修改密码
          </router-link>
          <div class="my-1 h-px bg-[var(--rule)]" />
          <button
            type="button"
            class="topbar-menu__item topbar-menu__item--danger"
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

<style scoped>
.topbar {
  background: rgba(244, 240, 232, 0.95);
}

.brand-mark {
  display: grid;
  width: 30px;
  height: 30px;
  place-items: center;
  border: 1.5px solid var(--ink);
  border-radius: var(--radius-xs);
  background: var(--paper-raised);
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.02em;
  line-height: 1;
  color: var(--ink);
}

.topbar-search {
  width: 100%;
  height: 40px;
  padding: 0 14px 0 36px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-md);
  background: var(--paper-raised);
  font-size: var(--text-sm);
  color: var(--ink);
  outline: none;
  transition:
    border-color var(--dur-fast) ease,
    box-shadow var(--dur-fast) ease;
}

.topbar-search::placeholder {
  color: var(--ink-faint);
}

.topbar-search:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}

.topbar-menu {
  background: var(--paper-raised);
  box-shadow: var(--shadow-2);
}

.topbar-menu__item {
  display: block;
  width: 100%;
  padding: 8px 12px;
  border-radius: var(--radius-xs);
  text-align: left;
  font-size: var(--text-sm);
  color: var(--ink);
  transition:
    background-color var(--dur-fast) ease,
    color var(--dur-fast) ease;
}

.topbar-menu__item:hover {
  background: var(--accent-soft);
  color: var(--accent-strong);
}

.topbar-menu__item--danger {
  color: var(--danger);
}

.topbar-menu__item--danger:hover {
  background: var(--danger-soft);
  color: var(--danger);
}
</style>
