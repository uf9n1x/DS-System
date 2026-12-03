<template>
  <div class="space-y-4">
    <div class="flex items-start justify-between gap-4">
      <div>
        <h1 class="text-xl font-semibold text-slate-800">{{ node?.name || '分类' }}</h1>
        <p class="mt-1 text-sm text-slate-500">
          {{ node?.node_type === 'category' ? '分类内容' : '节点详情' }}
          <PermissionBadge :permission="node?.permission" :restricted="node?.restricted" />
        </p>
      </div>
      <div class="flex flex-wrap gap-2">
        <template v-if="isRoot">
          <button class="btn-primary" @click="createRootCategory">新建根分类</button>
        </template>
        <template v-else>
          <button v-if="canManage" class="btn-primary" @click="createSubCategory">新建子分类</button>
          <button v-if="canManage" class="btn-secondary" @click="openTableWizard">新建资料表</button>
          <button v-if="canManage" class="btn-secondary" @click="uploadDocument">上传文档</button>
          <button v-if="canManage" class="btn-secondary" @click="aclVisible = true">授权</button>
          <button v-if="canManage" class="btn-secondary" @click="renameNode">重命名</button>
          <button v-if="canManage" class="btn-danger" @click="deleteNode">删除</button>
        </template>
      </div>
    </div>

    <div class="flex items-center gap-3 text-sm">
      <button
        v-for="option in filters"
        :key="option.value"
        :class="['tab', filter === option.value ? 'tab-active' : '']"
        @click="filter = option.value"
      >
        {{ option.label }}
      </button>
      <span class="ml-auto text-slate-400">{{ filteredChildren.length }} 项</span>
    </div>

    <div v-if="loading" class="py-10 text-center text-sm text-slate-400">加载中…</div>
    <EmptyState v-else-if="!filteredChildren.length" text="该分类下还没有内容" />
    <div v-else class="divide-y divide-slate-100 rounded-lg border border-slate-200 bg-white">
      <div
        v-for="child in filteredChildren"
        :key="child.id"
        class="flex items-center gap-3 px-4 py-3 hover:bg-slate-50"
      >
        <span class="text-lg">{{ iconOf(child) }}</span>
        <button class="flex-1 text-left" @click="openChild(child)">
          <span class="text-sm text-slate-800">{{ child.name }}</span>
          <span v-if="child.node_type === 'document'" class="ml-2 text-xs text-slate-400">
            {{ child.created_at?.slice(0, 10) }}
          </span>
        </button>
        <PermissionBadge :permission="child.permission" :restricted="child.restricted" />
        <button
          v-if="canManage"
          class="text-xs text-slate-400 hover:text-danger-600"
          @click="removeChild(child)"
        >
          删除
        </button>
      </div>
    </div>

    <!-- 建表向导 -->
    <div v-if="wizard.visible" class="fixed inset-0 z-40 flex items-center justify-center bg-black/30">
      <div class="w-[560px] max-h-[80vh] overflow-y-auto rounded-lg bg-white p-5 shadow-xl">
        <h3 class="text-base font-semibold">新建资料表</h3>
        <label class="mt-4 block text-sm text-slate-600">表显示名</label>
        <input v-model="wizard.name" class="input mt-1" />
        <div class="mt-3 flex items-center gap-2 text-sm">
          <button class="tab" :class="{ 'tab-active': wizard.mode === 'design' }" @click="wizard.mode = 'design'">
            字段设计器
          </button>
          <button class="tab" :class="{ 'tab-active': wizard.mode === 'import' }" @click="wizard.mode = 'import'">
            Excel/CSV 导入
          </button>
        </div>

        <div v-if="wizard.mode === 'design'" class="mt-4 space-y-2">
          <div v-for="(field, index) in wizard.fields" :key="index" class="flex gap-2">
            <input v-model="field.display_name" class="input flex-1" placeholder="显示名" />
            <select v-model="field.field_type" class="input w-32">
              <option v-for="type in fieldTypes" :key="type.value" :value="type.value">
                {{ type.label }}
              </option>
            </select>
            <button class="text-slate-400" @click="wizard.fields.splice(index, 1)">✕</button>
          </div>
          <button class="text-sm text-primary-600" @click="addField">+ 添加字段</button>
        </div>

        <div v-else class="mt-4 space-y-2">
          <input type="file" accept=".xlsx,.csv" @change="onPreviewFile" />
          <div v-if="wizard.preview.length" class="rounded border border-slate-200">
            <div
              v-for="(column, index) in wizard.preview"
              :key="index"
              class="flex items-center gap-2 border-b border-slate-100 px-3 py-2 last:border-0"
            >
              <span class="flex-1 text-sm">{{ column.display_name }}</span>
              <select v-model="column.field_type" class="input w-32">
                <option v-for="type in fieldTypes" :key="type.value" :value="type.value">
                  {{ type.label }}
                </option>
              </select>
            </div>
          </div>
        </div>

        <div class="mt-5 flex justify-end gap-2">
          <button class="btn-secondary" @click="wizard.visible = false">取消</button>
          <button class="btn-primary" :disabled="wizard.saving" @click="submitWizard">
            {{ wizard.saving ? '创建中…' : '创建' }}
          </button>
        </div>
      </div>
    </div>

    <AclPanel
      v-if="aclVisible && node?.id"
      :node-id="node.id"
      @close="aclVisible = false"
      @changed="load"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { nodesApi } from '../api/nodes'
import { tablesApi } from '../api/tables'
import { documentsApi } from '../api/documents'
import { errorMessage } from '../api/client'
import { useTreeStore } from '../store/tree'
import { useUiStore } from '../store/ui'
import PermissionBadge from '../components/PermissionBadge.vue'
import EmptyState from '../components/EmptyState.vue'
import AclPanel from '../components/AclPanel.vue'

// 分类页：混排展示子分类、资料表与文档，并提供新建入口
const route = useRoute()
const router = useRouter()
const treeStore = useTreeStore()
const ui = useUiStore()
const node = ref(null)
const loading = ref(false)
const filter = ref('all')
const aclVisible = ref(false)

const filters = [
  { value: 'all', label: '全部' },
  { value: 'category', label: '只看分类' },
  { value: 'table', label: '只看表' },
  { value: 'document', label: '只看文档' },
]

const fieldTypes = [
  { value: 'text', label: '单行文本' },
  { value: 'textarea', label: '多行文本' },
  { value: 'int', label: '整数' },
  { value: 'decimal', label: '小数' },
  { value: 'date', label: '日期' },
  { value: 'datetime', label: '日期时间' },
  { value: 'bool', label: '是否' },
  { value: 'select', label: '下拉选项' },
  { value: 'attachment', label: '附件' },
]

const wizard = reactive({
  visible: false,
  mode: 'design',
  name: '',
  fields: [{ display_name: '', field_type: 'text' }],
  preview: [],
  file: null,
  saving: false,
})

const isRoot = computed(() => route.params.nodeId === 'root')
const canManage = computed(() => !isRoot.value && node.value?.permission === 'manage')
const filteredChildren = computed(() => {
  const children = node.value?.children || []
  return filter.value === 'all'
    ? children
    : children.filter((child) => child.node_type === filter.value)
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
        permission: 'manage',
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

// 节点图标
function iconOf(child) {
  return { category: '📁', table: '📊', document: '📄' }[child.node_type] || '📄'
}

// 打开子节点
function openChild(child) {
  if (child.node_type === 'category') {
    router.push({ name: 'category', params: { nodeId: child.id } })
  } else if (child.node_type === 'table') {
    if (!child.table_id) {
      ui.toast('该资料表缺少元数据，请联系管理员修复', 'error')
      return
    }
    router.push({ name: 'table', params: { tableId: child.table_id } })
  } else {
    if (!child.document_id) {
      ui.toast('该文档缺少元数据，请联系管理员修复', 'error')
      return
    }
    router.push({ name: 'document', params: { documentId: child.document_id } })
  }
}

// 新建子分类
async function createSubCategory() {
  const name = await ui.prompt({
    title: '新建子分类',
    label: '子分类名称',
  })
  if (!name) return
  try {
    await nodesApi.create({ parent_id: node.value.id, node_type: 'category', name })
    await Promise.all([load(), treeStore.refresh()])
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

// 在根层新建分类（仅管理员，由后端校验）
async function createRootCategory() {
  const name = await ui.prompt({
    title: '新建根分类',
    label: '根分类名称',
  })
  if (!name) return
  try {
    await nodesApi.create({ parent_id: null, node_type: 'category', name })
    await load()
    await treeStore.refresh()
  } catch (error) {
    ui.toast(errorMessage(error, '新建失败'), 'error')
  }
}

// 打开建表向导
function openTableWizard() {
  if (isRoot.value) {
    ui.toast('请先进入具体分类再建表', 'error')
    return
  }
  wizard.visible = true
  wizard.mode = 'design'
  wizard.name = ''
  wizard.fields = [{ display_name: '', field_type: 'text' }]
  wizard.preview = []
  wizard.file = null
}

// 追加一个空字段
function addField() {
  wizard.fields.push({ display_name: '', field_type: 'text' })
}

// 选择导入文件并预览类型
async function onPreviewFile(event) {
  const file = event.target.files?.[0]
  if (!file) return
  wizard.file = file
  try {
    const response = await tablesApi.importPreview(file)
    wizard.preview = response.data.columns
    if (!wizard.name) {
      wizard.name = file.name.replace(/\.(xlsx|csv)$/i, '')
    }
  } catch (error) {
    ui.toast(errorMessage(error, '文件解析失败'), 'error')
  }
}

// 提交建表
async function submitWizard() {
  if (!wizard.name.trim()) {
    ui.toast('请填写表显示名', 'error')
    return
  }
  wizard.saving = true
  try {
    let response
    if (wizard.mode === 'design') {
      const fields = wizard.fields.filter((field) => field.display_name.trim())
      if (!fields.length) {
        ui.toast('至少需要一个字段', 'error')
        return
      }
      response = await tablesApi.create({
        parent_id: node.value.id,
        display_name: wizard.name,
        fields,
      })
    } else {
      if (!wizard.file) {
        ui.toast('请选择导入文件', 'error')
        return
      }
      response = await tablesApi.importNew(wizard.file, node.value.id, wizard.name)
    }
    wizard.visible = false
    await Promise.all([load(), treeStore.refresh()])
    router.push({ name: 'table', params: { tableId: response.data.table.id } })
  } catch (error) {
    ui.toast(errorMessage(error, '建表失败'), 'error')
  } finally {
    wizard.saving = false
  }
}

// 上传文档
async function uploadDocument() {
  if (isRoot.value) {
    ui.toast('请先进入具体分类再上传文档', 'error')
    return
  }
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
    message: `确定删除“${node.value.name}”及其全部子内容？`,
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
    message: `确定删除“${child.name}”？`,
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

watch(() => route.params.nodeId, load)
onMounted(load)
</script>

<style scoped>
.input {
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 6px 10px;
  font-size: 13px;
  outline: none;
}
.btn-primary {
  padding: 6px 14px;
  border-radius: 6px;
  background: #2563eb;
  color: #fff;
  font-size: 13px;
}
.btn-secondary {
  padding: 6px 14px;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  font-size: 13px;
}
.btn-danger {
  padding: 6px 14px;
  border-radius: 6px;
  background: #dc2626;
  color: #fff;
  font-size: 13px;
}
.tab {
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  color: #64748b;
}
.tab-active {
  background: #dbeafe;
  color: #1d4ed8;
}
</style>
