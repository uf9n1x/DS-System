<template>
  <div class="flex h-screen flex-col bg-transparent">
    <TopBar />
    <div class="mx-auto flex w-full max-w-[var(--shell-max)] flex-1 gap-4 px-3 py-3 sm:px-5 sm:py-4">
      <SideTree
        :active-id="activeNodeId"
        @open="openNode"
        @request="requestAccess"
        @create-root="createRootCategory"
      />
      <main class="flex min-w-0 flex-1 flex-col overflow-hidden">
        <div class="glass-panel--strong mb-3 flex h-11 shrink-0 items-center rounded-full px-4">
          <Breadcrumb :items="breadcrumb" />
        </div>
        <div class="glass-panel min-h-0 flex-1 overflow-y-auto p-4 sm:p-6">
          <router-view />
        </div>
      </main>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import TopBar from '../components/TopBar.vue'
import SideTree from '../components/SideTree.vue'
import Breadcrumb from '../components/Breadcrumb.vue'
import { useTreeStore } from '../store/tree'
import { nodesApi } from '../api/nodes'
import { errorMessage } from '../api/client'
import { useUiStore } from '../store/ui'

// 主框架：固定顶栏 + 侧树 + 内容区
const route = useRoute()
const router = useRouter()
const treeStore = useTreeStore()
const ui = useUiStore()

const activeNodeId = computed(() => route.params.nodeId || null)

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
  } else if (route.name === 'notifications') {
    items.push({ id: 'notifications', name: '通知中心' })
  } else if (route.name === 'changePassword') {
    items.push({ id: 'change-password', name: '修改密码' })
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
  treeStore.load().catch((error) => {
    ui.toast(errorMessage(error, '加载分类树失败'), 'error')
  })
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
