<template>
  <div class="space-y-4">
    <div class="flex items-start justify-between gap-4">
      <div>
        <h1 class="text-xl font-semibold text-slate-800">{{ store.meta?.display_name }}</h1>
        <p class="mt-1 text-sm text-slate-500">
          共 {{ store.total }} 行
          <span v-if="store.total > 50000" class="text-warning-600">（建议增加筛选条件）</span>
        </p>
      </div>
      <div class="flex flex-wrap gap-2">
        <button v-if="canEdit" class="btn-primary" @click="openEditor()">新增行</button>
        <button v-if="canManage" class="btn-secondary" @click="goDesigner">字段设计</button>
        <button class="btn-secondary" @click="exportData(false)">导出 Excel</button>
        <button class="btn-secondary" @click="exportData(true)">导出含附件</button>
        <label v-if="canEdit" class="btn-secondary cursor-pointer">
          导入
          <input type="file" accept=".xlsx,.csv" class="hidden" @change="onImport" />
        </label>
      </div>
    </div>

    <div class="flex flex-wrap gap-2">
      <input
        v-for="field in searchableFields"
        :key="field.name"
        v-model="filterInputs[field.name]"
        class="input w-44"
        :placeholder="`筛选${field.display_name}`"
        @keyup.enter="applyFilters"
      />
      <button class="btn-secondary" @click="applyFilters">筛选</button>
      <button class="btn-secondary" @click="clearFilters">清空</button>
    </div>

    <div v-if="store.loading" class="py-10 text-center text-sm text-slate-400">加载中…</div>
    <EmptyState v-else-if="!store.rows.length" text="暂无数据" />
    <div v-else class="overflow-x-auto rounded-lg border border-slate-200 bg-white">
      <table class="min-w-full text-sm">
        <thead class="bg-slate-50 text-slate-500">
          <tr>
            <th
              v-for="field in store.meta.fields"
              :key="field.name"
              class="cursor-pointer whitespace-nowrap px-3 py-2 text-left font-medium"
              @click="sortBy(field.name)"
            >
              {{ field.display_name }}
              <span v-if="store.sortBy === field.name">{{ store.sortDir === 'asc' ? '↑' : '↓' }}</span>
            </th>
            <th v-if="canEdit" class="px-3 py-2 text-right font-medium">操作</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-100">
          <tr v-for="row in store.rows" :key="row.id" class="hover:bg-slate-50">
            <td v-for="field in store.meta.fields" :key="field.name" class="px-3 py-2">
              <template v-if="field.field_type === 'attachment'">
                <button class="text-primary-600" @click="openAttachments(row, field)">
                  {{ (row[field.name] || []).length }} 个附件
                </button>
              </template>
              <template v-else-if="field.field_type === 'bool'">
                {{ row[field.name] === true ? '是' : row[field.name] === false ? '否' : '' }}
              </template>
              <template v-else>
                {{ row[field.name] }}
              </template>
            </td>
            <td v-if="canEdit" class="px-3 py-2 text-right">
              <button class="text-xs text-primary-600" @click="openEditor(row)">编辑</button>
              <button class="ml-3 text-xs text-danger-600" @click="removeRow(row)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="flex items-center justify-end gap-2 text-sm">
      <button class="btn-secondary" :disabled="store.page <= 1" @click="store.goPage(tableId, store.page - 1)">
        上一页
      </button>
      <span class="text-slate-500">
        {{ store.page }} / {{ Math.max(1, Math.ceil(store.total / store.pageSize)) }}
      </span>
      <button
        class="btn-secondary"
        :disabled="store.page * store.pageSize >= store.total"
        @click="store.goPage(tableId, store.page + 1)"
      >
        下一页
      </button>
    </div>

    <!-- 行编辑抽屉 -->
    <div v-if="editor.visible" class="fixed inset-0 z-40 flex justify-end bg-black/20">
      <div class="h-full w-[420px] overflow-y-auto bg-white p-5 shadow-xl">
        <h3 class="text-base font-semibold">{{ editor.row ? '编辑行' : '新增行' }}</h3>
        <div v-for="field in editableFields" :key="field.name" class="mt-3">
          <label class="block text-xs text-slate-500">
            {{ field.display_name }}
            <span v-if="field.is_required" class="text-danger-500">*</span>
          </label>
          <textarea
            v-if="field.field_type === 'textarea'"
            v-model="editor.values[field.name]"
            class="input mt-1 h-20"
          ></textarea>
          <select
            v-else-if="field.field_type === 'select'"
            v-model="editor.values[field.name]"
            class="input mt-1 w-full"
          >
            <option value="">（空）</option>
            <option v-for="option in field.options" :key="option" :value="option">{{ option }}</option>
          </select>
          <select
            v-else-if="field.field_type === 'bool'"
            v-model="editor.values[field.name]"
            class="input mt-1 w-full"
          >
            <option value="">（空）</option>
            <option :value="true">是</option>
            <option :value="false">否</option>
          </select>
          <input
            v-else
            v-model="editor.values[field.name]"
            class="input mt-1 w-full"
            :type="inputType(field.field_type)"
          />
        </div>
        <div class="mt-5 flex justify-end gap-2">
          <button class="btn-secondary" @click="editor.visible = false">取消</button>
          <button class="btn-primary" @click="saveRow">保存</button>
        </div>
      </div>
    </div>

    <!-- 附件面板 -->
    <div v-if="attachmentPanel.visible" class="fixed inset-0 z-40 flex items-center justify-center bg-black/30">
      <div class="w-[480px] rounded-lg bg-white p-5 shadow-xl">
        <h3 class="text-base font-semibold">附件</h3>
        <div class="mt-3 space-y-2">
          <div
            v-for="item in attachmentPanel.items"
            :key="item.id"
            class="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-sm"
          >
            <span>{{ item.filename }}（{{ Math.round(item.size / 1024) }} KB）</span>
            <button class="text-danger-600" @click="removeAttachment(item)">删除</button>
          </div>
        </div>
        <label class="btn-secondary mt-3 inline-block cursor-pointer">
          上传附件
          <input type="file" class="hidden" @change="uploadAttachment" />
        </label>
        <div class="mt-4 text-right">
          <button class="btn-secondary" @click="attachmentPanel.visible = false">关闭</button>
        </div>
      </div>
    </div>

    <ConflictDialog
      :visible="conflict.visible"
      :message="conflict.message"
      @overwrite="overwrite"
      @reload="reloadAfterConflict"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { tablesApi } from '../api/tables'
import { errorMessage } from '../api/client'
import { useTableStore } from '../store/table'
import { useUiStore } from '../store/ui'
import EmptyState from '../components/EmptyState.vue'
import ConflictDialog from '../components/ConflictDialog.vue'

// 表数据页：分页、排序、筛选、行编辑、附件与导入导出
const props = defineProps({ tableId: { type: String, required: true } })
const router = useRouter()
const store = useTableStore()
const ui = useUiStore()
const filterInputs = reactive({})

const editor = reactive({
  visible: false,
  row: null,
  values: {},
})

const attachmentPanel = reactive({
  visible: false,
  row: null,
  field: null,
  items: [],
})

const conflict = reactive({
  visible: false,
  message: '',
  values: {},
})

const canEdit = computed(() =>
  ['edit', 'manage'].includes(store.meta?.permission || '')
)
const canManage = computed(() => store.meta?.permission === 'manage')
const editableFields = computed(() =>
  (store.meta?.fields || []).filter((field) => field.field_type !== 'attachment')
)
const searchableFields = computed(() =>
  (store.meta?.fields || []).filter((field) =>
    ['text', 'textarea', 'select'].includes(field.field_type)
  )
)

// 加载元数据与第一页
async function load() {
  try {
    await store.loadMeta(props.tableId)
    await store.loadRows(props.tableId)
  } catch (error) {
    ui.toast(errorMessage(error, '加载资料表失败'), 'error')
  }
}

// 按列排序
function sortBy(name) {
  if (store.sortBy === name) {
    store.sortDir = store.sortDir === 'asc' ? 'desc' : 'asc'
  } else {
    store.sortBy = name
    store.sortDir = 'asc'
  }
  store.loadRows(props.tableId)
}

// 应用筛选
function applyFilters() {
  const filters = Object.fromEntries(
    Object.entries(filterInputs).filter(([, value]) => value)
  )
  store.applyFilters(props.tableId, filters)
}

// 清空筛选
function clearFilters() {
  Object.keys(filterInputs).forEach((key) => delete filterInputs[key])
  store.applyFilters(props.tableId, {})
}

// 打开行编辑器
function openEditor(row = null) {
  editor.row = row
  editor.values = row
    ? Object.fromEntries(
        editableFields.value.map((field) => [field.name, row[field.name]])
      )
    : {}
  editor.visible = true
}

// 输入框类型映射
function inputType(fieldType) {
  return {
    int: 'number',
    decimal: 'number',
    date: 'date',
    datetime: 'datetime-local',
  }[fieldType] || 'text'
}

// 保存行（新增或更新）
async function saveRow() {
  try {
    if (editor.row) {
      await tablesApi.updateRow(props.tableId, editor.row.id, {
        values: editor.values,
        version: editor.row._version,
      })
    } else {
      await tablesApi.createRow(props.tableId, editor.values)
    }
    editor.visible = false
    await store.loadRows(props.tableId)
  } catch (error) {
    if (error.response?.status === 409) {
      conflict.visible = true
      conflict.message = errorMessage(error, '记录已被他人修改')
      conflict.values = { ...editor.values }
      return
    }
    ui.toast(errorMessage(error, '保存失败'), 'error')
  }
}

// 强制覆盖冲突
async function overwrite() {
  conflict.visible = false
  try {
    await tablesApi.updateRow(props.tableId, editor.row.id, {
      values: conflict.values,
      version: editor.row._version,
      force: true,
    })
    editor.visible = false
    await store.loadRows(props.tableId)
  } catch (error) {
    ui.toast(errorMessage(error, '覆盖失败'), 'error')
  }
}

// 冲突后重新加载
async function reloadAfterConflict() {
  conflict.visible = false
  editor.visible = false
  await store.loadRows(props.tableId)
}

// 删除行
async function removeRow(row) {
  const confirmed = await ui.confirm({
    title: '删除行',
    message: '删除后不可恢复，确定删除该行？',
    confirmText: '删除',
    danger: true,
  })
  if (!confirmed) return
  try {
    await tablesApi.deleteRow(props.tableId, row.id)
    await store.loadRows(props.tableId)
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

// 打开附件面板
async function openAttachments(row, field) {
  const response = await tablesApi.attachments(props.tableId, row.id)
  attachmentPanel.row = row
  attachmentPanel.field = field
  attachmentPanel.items = response.data.attachments[field.id] || []
  attachmentPanel.visible = true
}

// 上传附件
async function uploadAttachment(event) {
  const file = event.target.files?.[0]
  if (!file) return
  try {
    await tablesApi.uploadAttachment(
      props.tableId,
      attachmentPanel.row.id,
      attachmentPanel.field.id,
      file
    )
    await openAttachments(attachmentPanel.row, attachmentPanel.field)
  } catch (error) {
    ui.toast(errorMessage(error, '上传失败'), 'error')
  }
}

// 删除附件
async function removeAttachment(item) {
  try {
    await tablesApi.deleteAttachment(
      props.tableId,
      attachmentPanel.row.id,
      item.id
    )
    await openAttachments(attachmentPanel.row, attachmentPanel.field)
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

// 导入数据
async function onImport(event) {
  const file = event.target.files?.[0]
  if (!file) return
  try {
    await tablesApi.importRows(props.tableId, file)
    await store.loadRows(props.tableId)
    ui.toast('导入成功', 'success')
  } catch (error) {
    const detail = error.response?.data?.detail
    if (error.response?.status === 409 && detail?.duplicate_rows) {
      const confirmed = await ui.confirm({
        title: '发现重复行',
        message: `检测到 ${detail.duplicate_rows} 行重复，仍要继续？`,
        confirmText: '继续导入',
      })
      if (confirmed) {
        await tablesApi.importRows(props.tableId, file, true)
        await store.loadRows(props.tableId)
        return
      }
    }
    ui.toast(errorMessage(error, '导入失败'), 'error')
  }
}

// 导出数据
function exportData(includeAttachments) {
  const params = { format: 'xlsx' }
  if (includeAttachments) params.include_attachments = 'true'
  if (store.sortBy) params.sort_by = store.sortBy
  params.sort_dir = store.sortDir
  Object.assign(params, store.filters)
  window.open(tablesApi.exportUrl(props.tableId, params), '_blank')
}

// 跳转字段设计
function goDesigner() {
  router.push({ name: 'tableDesigner', params: { tableId: props.tableId } })
}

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
</style>
