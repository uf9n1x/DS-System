<template>
  <div class="h-screen flex flex-col bg-transparent">
    <TopBar />
    <div class="flex flex-1 min-h-0">
      <SideTree
        :active-id="activeNodeId"
        @open="openNode"
        @request="requestAccess"
        @create-root="createRootCategory"
      />
      <main class="flex-1 min-w-0 overflow-y-auto p-6">
        <router-view />
      </main>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import TopBar from '../components/TopBar.vue'
import SideTree from '../components/SideTree.vue'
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
