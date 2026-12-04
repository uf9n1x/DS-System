<template>
  <div class="category">
    <header class="category__head">
      <div class="category__title-group">
        <h1 class="category__title">{{ node?.name || '分类' }}</h1>
        <span v-if="node?.permission || node?.restricted" class="category__badge">
          {{ permissionLabel }}
        </span>
      </div>

      <div class="category__actions">
        <template v-if="isRoot && isAdmin">
          <button type="button" class="button pressable button--primary" @click="createRootCategory">
            新建分类
          </button>
        </template>
        <template v-else-if="canManage">
          <button type="button" class="button pressable button--primary" @click="wizardVisible = true">
            新建资料表
          </button>
          <button
            type="button"
            class="button pressable button--ghost"
            :aria-expanded="moreOpen"
            aria-haspopup="menu"
            @click="toggleMore"
          >
            更多
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <path d="M6 9l6 6 6-6" />
            </svg>
          </button>
          <div
            v-if="moreOpen"
            class="category__menu"
            role="menu"
            @keydown.esc="closeMore"
          >
            <button ref="firstMenuItem" type="button" role="menuitem" @click="run(createSubCategory)">新建子分类</button>
            <button type="button" role="menuitem" @click="run(uploadDocument)">上传文档</button>
            <button type="button" role="menuitem" @click="run(openAcl)">授权</button>
            <button type="button" role="menuitem" @click="run(renameNode)">重命名</button>
            <button type="button" role="menuitem" class="is-danger" @click="run(deleteNode)">删除</button>
          </div>
        </template>
      </div>
    </header>

    <div class="category__toolbar">
      <SegmentedControl
        v-model="filter"
        label="内容筛选"
        :options="filterOptions"
      />
      <span class="category__count">{{ filteredChildren.length }} 项</span>
    </div>

    <div v-if="loading" class="category__grid" aria-hidden="true">
      <div v-for="index in 4" :key="index" class="category__skeleton" />
    </div>
    <div v-else-if="!filteredChildren.length" class="category__empty">
      <EmptyState
        :text="emptyText"
        :action-label="emptyActionLabel"
        @action="onEmptyAction"
      />
    </div>
    <div v-else class="category__grid">
      <ContentCard
        v-for="child in filteredChildren"
        :key="child.id"
        :item="child"
        :can-manage="canManage"
        @open="openChild"
        @remove="removeChild"
      />
    </div>

    <TableWizardDrawer
      :visible="wizardVisible"
      :saving="wizardSaving"
      :preview-columns="wizardPreview"
      @close="wizardVisible = false"
      @preview="previewImport"
      @submit="submitWizard"
    />

    <AclPanel
      v-if="aclVisible && node?.id"
      :node-id="node.id"
      @close="aclVisible = false"
      @changed="load"
    />
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { nodesApi } from '../api/nodes'
import { tablesApi } from '../api/tables'
import { documentsApi } from '../api/documents'
import { errorMessage } from '../api/client'
import { useTreeStore } from '../store/tree'
import { useUiStore } from '../store/ui'
import { useAuthStore } from '../store/auth'
import ContentCard from '../components/ContentCard.vue'
import EmptyState from '../components/EmptyState.vue'
import SegmentedControl from '../components/SegmentedControl.vue'
import TableWizardDrawer from '../components/TableWizardDrawer.vue'
import AclPanel from '../components/AclPanel.vue'

// 分类页：卡片流展示子分类、资料表与文档，操作按主次收纳
const route = useRoute()
const router = useRouter()
const treeStore = useTreeStore()
const ui = useUiStore()
const auth = useAuthStore()
const node = ref(null)
const loading = ref(false)
const filter = ref('all')
const aclVisible = ref(false)
const moreOpen = ref(false)
const firstMenuItem = ref(null)
const wizardVisible = ref(false)
const wizardSaving = ref(false)
const wizardPreview = ref([])

const isRoot = computed(() => route.params.nodeId === 'root')
const isAdmin = computed(() => auth.user?.role === 'admin')
const canManage = computed(() => !isRoot.value && node.value?.permission === 'manage')

const children = computed(() => node.value?.children || [])
const counts = computed(() => ({
  all: children.value.length,
  category: children.value.filter((item) => item.node_type === 'category').length,
  table: children.value.filter((item) => item.node_type === 'table').length,
  document: children.value.filter((item) => item.node_type === 'document').length,
}))

const filterOptions = computed(() => [
  { value: 'all', label: '全部', count: counts.value.all },
  { value: 'category', label: '分类', count: counts.value.category },
  { value: 'table', label: '表', count: counts.value.table },
  { value: 'document', label: '文档', count: counts.value.document },
])

const filteredChildren = computed(() => (
  filter.value === 'all'
    ? children.value
    : children.value.filter((child) => child.node_type === filter.value)
))

const permissionLabel = computed(() => {
  if (node.value?.restricted) return '受限'
  return {
    view: '只读',
    edit: '可编辑',
    manage: '可管理',
  }[node.value?.permission] || ''
})

const emptyText = computed(() => (
  filter.value === 'all' ? '这里还没有内容' : '该类型下暂无内容'
))
const emptyActionLabel = computed(() => {
  if (!canManage.value) {
    return isRoot.value && isAdmin.value ? '新建分类' : ''
  }
  return filter.value === 'document' ? '上传文档' : '新建资料表'
})

// 加载节点详情与直接子节点；nodeId 为 root 时展示顶层分类
async function load() {
  loading.value = true
  try {
    if (route.params.nodeId === 'root') {
      await treeStore.load()
      node.value = {
        id: null,
        name: '全部资料',
        node_type: 'category',
        permission: null,
        children: treeStore.tree,
      }
    } else {
      const [detailResponse, childResponse] = await Promise.all([
        nodesApi.detail(route.params.nodeId),
        nodesApi.children(route.params.nodeId),
      ])
      node.value = {
        ...detailResponse.data.node,
        children: childResponse.data.children,
      }
    }
  } catch (error) {
    ui.toast(errorMessage(error, '加载分类失败'), 'error')
  } finally {
    loading.value = false
  }
}

// 打开子节点
function openChild(child) {
  if (child.restricted) {
    requestAccess(child)
    return
  }
  if (child.node_type === 'category') {
    router.push({ name: 'category', params: { nodeId: child.id } })
  } else if (child.node_type === 'table') {
    if (!child.table_id) {
      ui.toast('资料表元数据缺失', 'error')
      return
    }
    router.push({ name: 'table', params: { tableId: child.table_id } })
  } else {
    if (!child.document_id) {
      ui.toast('文档元数据缺失', 'error')
      return
    }
    router.push({ name: 'document', params: { documentId: child.document_id } })
  }
}

// 受限节点申请访问
async function requestAccess(item) {
  const reason = await ui.prompt({
    title: '申请访问',
    label: `“${item.name}”的访问理由`,
  })
  if (!reason) return
  try {
    await nodesApi.requestAccess(item.id, reason)
    ui.toast('申请已提交', 'success')
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

// 新建子分类
async function createSubCategory() {
  const name = await ui.prompt({
    title: '新建子分类',
    label: '分类名称',
  })
  if (!name) return
  try {
    await nodesApi.create({ parent_id: node.value.id, node_type: 'category', name })
    await Promise.all([load(), treeStore.refresh()])
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

// 在根层新建分类
async function createRootCategory() {
  const name = await ui.prompt({
    title: '新建分类',
    label: '分类名称',
  })
  if (!name) return
  try {
    await nodesApi.create({ parent_id: null, node_type: 'category', name })
    await Promise.all([load(), treeStore.refresh()])
  } catch (error) {
    ui.toast(errorMessage(error, '新建失败'), 'error')
  }
}

// 解析导入文件并回填预览列
async function previewImport(file) {
  try {
    const response = await tablesApi.importPreview(file)
    wizardPreview.value = response.data.columns
  } catch (error) {
    ui.toast(errorMessage(error, '文件解析失败'), 'error')
  }
}

// 提交建表草稿
async function submitWizard(draft) {
  if (!draft.name) {
    ui.toast('请填写表名', 'error')
    return
  }
  if (draft.mode === 'design' && !draft.fields.length) {
    ui.toast('至少需要一个字段', 'error')
    return
  }
  wizardSaving.value = true
  try {
    const response = draft.mode === 'design'
      ? await tablesApi.create({
        parent_id: node.value.id,
        display_name: draft.name,
        fields: draft.fields,
      })
      : await tablesApi.importNew(draft.file, node.value.id, draft.name)
    wizardVisible.value = false
    wizardPreview.value = []
    await Promise.all([load(), treeStore.refresh()])
    router.push({ name: 'table', params: { tableId: response.data.table.id } })
  } catch (error) {
    ui.toast(errorMessage(error, '建表失败'), 'error')
  } finally {
    wizardSaving.value = false
  }
}

// 上传文档
async function uploadDocument() {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = [
    '.docx', '.pdf', '.txt', '.md', '.jpg', '.jpeg', '.png',
    '.xlsx', '.csv', '.pptx', '.ppt', '.zip', '.rar', '.7z', '.tar', '.gz',
  ].join(',')
  input.onchange = async () => {
    const file = input.files?.[0]
    if (!file) return
    const title = await ui.prompt({
      title: '上传文档',
      label: '文档标题',
      defaultValue: file.name.replace(/\.[^.]+$/, ''),
    })
    if (!title) return
    try {
      const response = await documentsApi.create(node.value.id, title, file)
      await Promise.all([load(), treeStore.refresh()])
      router.push({
        name: 'document',
        params: { documentId: response.data.document.id },
      })
    } catch (error) {
      ui.toast(errorMessage(error, '上传失败'), 'error')
    }
  }
  input.click()
}

// 打开授权面板
function openAcl() {
  aclVisible.value = true
}

// 重命名当前节点
async function renameNode() {
  const name = await ui.prompt({
    title: '重命名',
    label: '新名称',
    defaultValue: node.value.name,
  })
  if (!name || name === node.value.name) return
  try {
    await nodesApi.update(node.value.id, { name })
    await Promise.all([load(), treeStore.refresh()])
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

// 删除当前节点
async function deleteNode() {
  const confirmed = await ui.confirm({
    title: '删除分类',
    message: `删除“${node.value.name}”及全部子内容？`,
    confirmText: '删除',
    danger: true,
  })
  if (!confirmed) return
  try {
    await nodesApi.remove(node.value.id)
    await treeStore.refresh()
    router.push('/')
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

// 删除子节点
async function removeChild(child) {
  const confirmed = await ui.confirm({
    title: '删除内容',
    message: `删除“${child.name}”？`,
    confirmText: '删除',
    danger: true,
  })
  if (!confirmed) return
  try {
    await nodesApi.remove(child.id)
    await Promise.all([load(), treeStore.refresh()])
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

// 菜单动作统一关闭菜单
function run(action) {
  closeMore()
  action()
}

// 打开更多菜单后聚焦首项，便于键盘操作
async function toggleMore() {
  moreOpen.value = !moreOpen.value
  if (moreOpen.value) {
    await nextTick()
    firstMenuItem.value?.focus()
  }
}

// 关闭更多菜单并把焦点还给“更多”按钮
function closeMore() {
  moreOpen.value = false
  nextTick(() => {
    document.querySelector('.category__actions .button--ghost')?.focus()
  })
}

// 空状态主操作
function onEmptyAction() {
  if (isRoot.value) {
    createRootCategory()
  } else if (filter.value === 'document') {
    uploadDocument()
  } else {
    wizardVisible.value = true
  }
}

// 点击空白处关闭更多菜单
function onDocumentClick(event) {
  if (!event.target.closest('.category__actions')) {
    closeMore()
  }
}

onMounted(() => {
  document.addEventListener('click', onDocumentClick)
  load()
})
onBeforeUnmount(() => document.removeEventListener('click', onDocumentClick))
watch(() => route.params.nodeId, load)
</script>

<style scoped>
.category {
  display: flex;
  flex-direction: column;
  gap: var(--space-5);
}

.category__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
}

.category__title-group {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  min-width: 0;
}

.category__title {
  overflow: hidden;
  font-size: var(--text-2xl);
  font-weight: 700;
  letter-spacing: -0.03em;
  color: var(--ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.category__badge {
  padding: 3px 10px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  background: rgba(255, 255, 255, 0.6);
  font-size: 11px;
  color: var(--ink-soft);
}

.category__actions {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.button {
  display: inline-flex;
  height: 40px;
  align-items: center;
  gap: 6px;
  padding: 0 16px;
  border-radius: var(--radius-sm);
  font-size: var(--text-sm);
  font-weight: 500;
  transition:
    background-color var(--dur-fast) ease,
    border-color var(--dur-fast) ease,
    color var(--dur-fast) ease;
}

.button svg {
  width: 14px;
  height: 14px;
}

.button--primary {
  background: var(--accent);
  color: #fff;
  box-shadow: 0 8px 18px rgba(47, 124, 246, 0.24);
}

.button--primary:hover {
  background: var(--accent-strong);
}

.button--ghost {
  border: 1px solid var(--line-strong);
  background: rgba(255, 255, 255, 0.6);
  color: var(--ink-soft);
}

.button--ghost:hover {
  color: var(--ink);
  background: rgba(255, 255, 255, 0.9);
}

.category__menu {
  position: absolute;
  top: calc(100% + 6px);
  right: 0;
  z-index: 20;
  display: flex;
  width: 160px;
  flex-direction: column;
  padding: 5px;
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-md);
  background: var(--glass-strong);
  box-shadow: var(--shadow-2);
  backdrop-filter: blur(18px);
}

.category__menu button {
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  text-align: left;
  font-size: var(--text-sm);
  color: var(--ink);
}

.category__menu button:hover {
  background: rgba(255, 255, 255, 0.8);
}

.category__menu button.is-danger {
  color: var(--danger);
}

.category__toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
}

.category__count {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.category__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: var(--space-3);
}

.category__empty {
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: rgba(255, 255, 255, 0.42);
}

.category__skeleton {
  height: 76px;
  border-radius: var(--radius-md);
  background: linear-gradient(
    90deg,
    rgba(255, 255, 255, 0.4),
    rgba(255, 255, 255, 0.75),
    rgba(255, 255, 255, 0.4)
  );
  background-size: 200% 100%;
  animation: shimmer 1.4s linear infinite;
}

@media (max-width: 767px) {
  .category__title {
    font-size: var(--text-xl);
  }

  .category__actions {
    width: 100%;
  }

  .category__actions .button {
    flex: 1;
    justify-content: center;
  }

  .category__grid {
    grid-template-columns: 1fr;
  }
}

@keyframes shimmer {
  from { background-position: 200% 0; }
  to { background-position: -200% 0; }
}

@media (prefers-reduced-motion: reduce) {
  .category__skeleton {
    animation: none;
  }
}
</style>
