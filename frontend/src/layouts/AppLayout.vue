<template>
  <div class="flex h-screen flex-col bg-transparent">
    <TopBar />
    <div class="app-layout__body flex w-full min-h-0 flex-1 gap-6 overflow-hidden px-4 py-4 sm:px-6 lg:px-8 xl:px-10">
      <button
        type="button"
        class="mobile-tree-toggle lg:hidden"
        aria-label="打开分类"
        :aria-expanded="mobileTreeOpen"
        @click="mobileTreeOpen = true"
      >
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
          <path d="M4 6h16M4 12h16M4 18h16" />
        </svg>
      </button>
      <SideTree
        :active-id="activeNodeId"
        :mobile-open="mobileTreeOpen"
        @open="openNode"
        @request="requestAccess"
        @create-root="createRootCategory"
        @close="mobileTreeOpen = false"
      />
      <main class="flex min-w-0 flex-1 flex-col overflow-hidden">
        <div class="mb-4 flex h-9 shrink-0 items-center border-b border-[var(--rule)] pb-2">
          <Breadcrumb :items="breadcrumb" />
        </div>
        <div ref="contentEl" class="min-h-0 flex-1 overflow-y-auto">
          <router-view />
        </div>
      </main>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import TopBar from '../components/TopBar.vue'
import SideTree from '../components/SideTree.vue'
import Breadcrumb from '../components/Breadcrumb.vue'
import { useTreeStore } from '../store/tree'
import { nodesApi } from '../api/nodes'
import { errorMessage } from '../api/client'
import { useUiStore } from '../store/ui'
import { useAuthStore } from '../store/auth'

// 主框架：固定顶栏 + 侧树 + 内容区
const route = useRoute()
const router = useRouter()
const treeStore = useTreeStore()
const ui = useUiStore()
const auth = useAuthStore()

const activeNodeId = computed(() => route.params.nodeId || null)
const mobileTreeOpen = ref(false)
const contentEl = ref(null)

// 根据当前树与路由生成面包屑
const breadcrumb = computed(() => {
  const items = [{ id: 'root', name: '全部资料', to: { name: 'category', params: { nodeId: 'root' } } }]
  if (route.name === 'category' && route.params.nodeId !== 'root') {
    const path = findPath(treeStore.tree, route.params.nodeId)
    items.push(...path.map((node) => ({
      id: node.id,
      name: node.name,
      to: { name: 'category', params: { nodeId: node.id } },
    })))
  } else if (route.name === 'search') {
    items.push({ id: 'search', name: '搜索结果' })
  } else if (route.name === 'recycleBin') {
    items.push({ id: 'recycle', name: '回收站' })
  } else if (route.name === 'adminUsers') {
    items.push({ id: 'admin-users', name: '用户管理' })
  } else if (route.name === 'adminGroups') {
    items.push({ id: 'admin-groups', name: '用户组' })
  } else if (route.name === 'auditLogs') {
    items.push({ id: 'audit', name: '审计日志' })
  } else if (route.name === 'accessRequests') {
    items.push({ id: 'access-requests', name: '访问申请' })
  } else if (route.name === 'myRequests') {
    items.push({ id: 'my-requests', name: '我的申请' })
  } else if (route.name === 'notifications') {
    items.push({ id: 'notifications', name: '通知中心' })
  } else if (route.name === 'profile') {
    items.push({ id: 'profile', name: '个人设置' })
  }
  return items
})

// 在树中查找节点路径
function findPath(nodes, targetId, trail = []) {
  for (const node of nodes || []) {
    const next = [...trail, node]
    if (String(node.id) === String(targetId)) return next
    const found = findPath(node.children, targetId, next)
    if (found.length) return found
  }
  return []
}

onMounted(() => {
  // 强制改密用户访问个人页时，后端会拒绝树接口；此时不发起必然 403 的请求
  if (auth.user?.must_change_password) return
  treeStore.load().catch((error) => {
    if (
      error?.response?.status === 403
      && error?.response?.data?.code === 'password_change_required'
    ) {
      return
    }
    ui.toast(errorMessage(error, '加载分类树失败'), 'error')
  })
})

// 路由切换后收起移动端分类抽屉
watch(() => route.fullPath, () => {
  mobileTreeOpen.value = false
})

// 打开节点：分类/表/文档分别跳转
function openNode(node) {
  if (node.node_type === 'category') {
    router.push({ name: 'category', params: { nodeId: node.id } })
  } else if (node.node_type === 'table') {
    if (!node.table_id) {
      ui.toast('该资料表缺少元数据，请联系管理员修复', 'error')
      return
    }
    router.push({ name: 'table', params: { tableId: node.table_id } })
  } else if (node.node_type === 'document') {
    if (!node.document_id) {
      ui.toast('该文档缺少元数据，请联系管理员修复', 'error')
      return
    }
    router.push({ name: 'document', params: { documentId: node.document_id } })
  }
  // 点击当前已打开的同一节点时路由不会变化，组件也不会重新挂载，
  // 预览区会保留上一次的滚动位置。push 之后再复位，并补一帧兜底。
  resetContentScrollSoon()
}

/**
 * 在路由切换后把主内容区与预览区复位到顶部。
 *
 * @returns {void}
 */
function resetContentScroll() {
  if (contentEl.value) contentEl.value.scrollTop = 0
  // PDF/docx 预览自带滚动层，也要一并复位
  document
    .querySelectorAll('.reader__pdf, .reader__docx, .reader__text')
    .forEach((element) => { element.scrollTop = 0 })
}

/**
 * 路由更新后再复位滚动，覆盖"重复点击同一节点"与异步渲染两种时序。
 *
 * @returns {void}
 */
function resetContentScrollSoon() {
  nextTick(() => {
    resetContentScroll()
    window.setTimeout(resetContentScroll, 120)
  })
}

// 受限节点申请访问
async function requestAccess(node) {
  const reason = await ui.prompt({
    title: '申请访问',
    label: `申请访问“${node.name}”的理由`,
    placeholder: '请说明用途',
  })
  if (!reason) return
  try {
    await nodesApi.requestAccess(node.id, reason)
    ui.toast('申请已提交，等待审批', 'success')
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

// 新建根分类
async function createRootCategory() {
  const name = await ui.prompt({
    title: '新建根分类',
    label: '分类名称',
  })
  if (!name) return
  try {
    await nodesApi.create({ parent_id: null, node_type: 'category', name })
    await treeStore.refresh()
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}
</script>

<style scoped>
.mobile-tree-toggle {
  position: fixed;
  bottom: 20px;
  left: 20px;
  z-index: 50;
  display: grid;
  width: 48px;
  height: 48px;
  place-items: center;
  border: 1px solid var(--rule);
  border-radius: 50%;
  background: var(--paper-raised);
  color: var(--ink-soft);
  box-shadow: var(--shadow-2);
}

.mobile-tree-toggle svg {
  width: 20px;
  height: 20px;
}

@media (min-width: 1024px) {
  .mobile-tree-toggle {
    display: none;
  }
}
</style>
