<template>
  <div class="table-view">
    <header class="table-view__head">
      <div class="table-view__title-group">
        <h1 class="table-view__title">{{ store.meta?.display_name || '资料表' }}</h1>
        <span class="table-view__meta">
          {{ store.total }} 行
          <span v-if="store.meta?.permission" class="table-view__badge">{{ permissionLabel }}</span>
        </span>
      </div>

      <div class="table-view__actions">
        <button v-if="canEdit" type="button" class="button pressable button--primary" @click="openEditor()">
          新增行
        </button>
        <button type="button" class="button pressable button--ghost" @click="exportData(false)">导出</button>
        <button
          type="button"
          class="button pressable button--ghost"
          :aria-expanded="moreOpen"
          aria-haspopup="menu"
          @click="moreOpen = !moreOpen"
        >
          更多
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path d="M6 9l6 6 6-6" />
          </svg>
        </button>
        <div v-if="moreOpen" class="table-view__menu" role="menu">
          <button v-if="canManage" type="button" role="menuitem" @click="run(goDesigner)">字段设计</button>
          <button type="button" role="menuitem" @click="run(() => exportData(true))">导出含附件</button>
          <label v-if="canEdit" class="table-view__menu-upload">
            导入数据
            <input type="file" accept=".xlsx,.csv" class="sr-only" @change="onImport" />
          </label>
        </div>
      </div>
    </header>

    <div class="table-view__toolbar">
      <div class="table-view__filters">
        <input
          v-for="field in searchableFields"
          :key="field.name"
          v-model="filterInputs[field.name]"
          class="table-view__input"
          :placeholder="field.display_name"
          :aria-label="`筛选${field.display_name}`"
          @keyup.enter="applyFilters"
        />
        <button type="button" class="table-view__filter-btn" @click="applyFilters">筛选</button>
        <button
          v-if="Object.keys(store.filters).length"
          type="button"
          class="table-view__filter-btn"
          @click="clearFilters"
        >
          清空全部
        </button>
      </div>
      <span v-if="store.total > 50000" class="table-view__warning">建议增加筛选</span>
    </div>

    <div v-if="activeFilters.length" class="table-view__chips">
      <span v-for="item in activeFilters" :key="item.name" class="filter-chip">
        <span class="filter-chip__label">{{ item.label }}</span>
        <span class="filter-chip__value">{{ item.value }}</span>
        <button
          type="button"
          class="filter-chip__remove"
          :aria-label="`移除${item.label}筛选`"
          @click="removeFilter(item.name)"
        >
          ×
        </button>
      </span>
    </div>

    <EmptyState v-if="!store.loading && !store.rows.length && !loadError" text="暂无数据" />
    <DataTable
      v-else
      :fields="store.meta?.fields || []"
      :rows="store.rows"
      :can-edit="canEdit"
      :loading="store.loading"
      :error="loadError"
      :sort-by="store.sortBy"
      :sort-dir="store.sortDir"
      @edit="openEditor"
      @remove="removeRow"
      @sort="sortBy"
      @retry="load"
      @attachments="openAttachments"
    />

    <div v-if="store.total > store.pageSize" class="table-view__pager">
      <button
        type="button"
        class="table-view__page-btn"
        :disabled="store.page <= 1"
        @click="store.goPage(tableId, store.page - 1)"
      >
        上一页
      </button>
      <span class="table-view__page-num">
        {{ store.page }} / {{ Math.max(1, Math.ceil(store.total / store.pageSize)) }}
      </span>
      <button
        type="button"
        class="table-view__page-btn"
        :disabled="store.page * store.pageSize >= store.total"
        @click="store.goPage(tableId, store.page + 1)"
      >
        下一页
      </button>
    </div>

    <RowDrawer
      :visible="editor.visible"
      :fields="editableFields"
      :row="editor.row"
      :saving="editor.saving"
      @close="editor.visible = false"
      @submit="saveRow"
    />

    <div v-if="attachmentPanel.visible" class="attachment-overlay" @click.self="attachmentPanel.visible = false">
      <div
        ref="attachmentDialog"
        class="attachment-panel"
        role="dialog"
        aria-modal="true"
        aria-label="附件"
        tabindex="-1"
      >
        <header class="attachment-panel__head">
          <h2>附件</h2>
          <button
            type="button"
            class="attachment-panel__close"
            aria-label="关闭"
            data-autofocus
            @click="attachmentPanel.visible = false"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <path d="M6 6l12 12M18 6L6 18" />
            </svg>
          </button>
        </header>
        <div class="attachment-panel__list">
          <div v-for="item in attachmentPanel.items" :key="item.id" class="attachment-panel__item">
            <span class="attachment-panel__name">{{ item.filename }}</span>
            <span class="attachment-panel__size">{{ Math.round(item.size / 1024) }} KB</span>
            <button type="button" class="attachment-panel__download" @click="downloadAttachment(item)">
              下载
            </button>
            <button type="button" class="attachment-panel__remove" @click="removeAttachment(item)">
              删除
            </button>
          </div>
          <p v-if="!attachmentPanel.items.length" class="attachment-panel__empty">暂无附件</p>
        </div>
        <label class="attachment-panel__upload">
          上传附件
          <input type="file" class="sr-only" @change="uploadAttachment" />
        </label>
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
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { tablesApi } from '../api/tables'
import { errorMessage, saveBlob } from '../api/client'
import { useTableStore } from '../store/table'
import { useUiStore } from '../store/ui'
import DataTable from '../components/DataTable.vue'
import RowDrawer from '../components/RowDrawer.vue'
import EmptyState from '../components/EmptyState.vue'
import ConflictDialog from '../components/ConflictDialog.vue'
import { useFocusTrap } from '../composables/useFocusTrap'

// 表数据页：分页、排序、筛选、行编辑、附件与导入导出
const props = defineProps({ tableId: { type: String, required: true } })
const router = useRouter()
const store = useTableStore()
const ui = useUiStore()
const filterInputs = reactive({})
const loadError = ref('')
const moreOpen = ref(false)
const attachmentDialog = ref(null)

const editor = reactive({
  visible: false,
  row: null,
  saving: false,
})

const attachmentPanel = reactive({
  visible: false,
  row: null,
  field: null,
  items: [],
})

// 附件面板焦点管理：ESC 关闭并归还焦点
useFocusTrap(
  attachmentDialog,
  computed(() => attachmentPanel.visible),
  () => { attachmentPanel.visible = false },
)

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
const permissionLabel = computed(() => ({
  view: '只读',
  edit: '可编辑',
  manage: '可管理',
}[store.meta?.permission] || ''))

// 已生效的筛选条件，用于展示可移除的条件胶囊
const activeFilters = computed(() => (
  Object.entries(store.filters).map(([name, value]) => ({
    name,
    value,
    label: (store.meta?.fields || []).find((field) => field.name === name)?.display_name
      || name,
  }))
))

// 加载元数据与第一页
async function load() {
  loadError.value = ''
  try {
    await store.loadMeta(props.tableId)
    await store.loadRows(props.tableId)
  } catch (error) {
    loadError.value = errorMessage(error, '加载资料表失败')
    ui.toast(loadError.value, 'error')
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

// 移除单个筛选条件
function removeFilter(name) {
  delete filterInputs[name]
  const next = { ...store.filters }
  delete next[name]
  store.applyFilters(props.tableId, next)
}

// 打开行编辑器
function openEditor(row = null) {
  editor.row = row
  editor.visible = true
}

// 保存行（新增或更新）
async function saveRow(values) {
  editor.saving = true
  try {
    if (editor.row) {
      await tablesApi.updateRow(props.tableId, editor.row.id, {
        values,
        version: editor.row._version,
      })
    } else {
      await tablesApi.createRow(props.tableId, values)
    }
    editor.visible = false
    await store.loadRows(props.tableId)
  } catch (error) {
    if (error.response?.status === 409) {
      conflict.visible = true
      conflict.message = errorMessage(error, '记录已被他人修改')
      conflict.values = { ...values }
      return
    }
    ui.toast(errorMessage(error, '保存失败'), 'error')
  } finally {
    editor.saving = false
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
async function openAttachments({ row, field }) {
  try {
    const response = await tablesApi.attachments(props.tableId, row.id)
    attachmentPanel.row = row
    attachmentPanel.field = field
    attachmentPanel.items = response.data.attachments[field.id] || []
    attachmentPanel.visible = true
  } catch (error) {
    ui.toast(errorMessage(error, '加载附件失败'), 'error')
  }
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
    event.target.value = ''
    await openAttachments(attachmentPanel)
    await store.loadRows(props.tableId)
  } catch (error) {
    ui.toast(errorMessage(error, '上传失败'), 'error')
  }
}

// 删除附件
async function removeAttachment(item) {
  try {
    await tablesApi.deleteAttachment(props.tableId, attachmentPanel.row.id, item.id)
    await openAttachments(attachmentPanel)
    await store.loadRows(props.tableId)
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

// 下载附件：先带鉴权取回 Blob，再触发本地保存
async function downloadAttachment(item) {
  try {
    const blob = await tablesApi.downloadAttachment(
      props.tableId, attachmentPanel.row.id, item.id
    )
    saveBlob(blob, item.filename || 'attachment')
  } catch (error) {
    ui.toast(errorMessage(error, '下载失败'), 'error')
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

// 导出数据：先带鉴权取回 Blob，再触发本地下载
async function exportData(includeAttachments) {
  const params = { format: 'xlsx' }
  if (includeAttachments) params.include_attachments = 'true'
  if (store.sortBy) params.sort_by = store.sortBy
  params.sort_dir = store.sortDir
  Object.assign(params, store.filters)
  try {
    const blob = await tablesApi.exportBlob(props.tableId, params)
    const name = `${store.meta?.display_name || '资料表'}.xlsx`
    saveBlob(blob, name)
  } catch (error) {
    ui.toast(errorMessage(error, '导出失败'), 'error')
  }
}

// 跳转字段设计
function goDesigner() {
  router.push({ name: 'tableDesigner', params: { tableId: props.tableId } })
}

// 菜单动作统一关闭菜单
function run(action) {
  moreOpen.value = false
  action()
}

// 点击空白处关闭更多菜单
function onDocumentClick(event) {
  if (!event.target.closest('.table-view__actions')) {
    moreOpen.value = false
  }
}

onMounted(() => {
  document.addEventListener('click', onDocumentClick)
  load()
})
onBeforeUnmount(() => document.removeEventListener('click', onDocumentClick))
</script>

<style scoped>
.table-view {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.table-view__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
}

.table-view__title-group {
  display: flex;
  align-items: baseline;
  gap: var(--space-3);
  min-width: 0;
}

.table-view__title {
  overflow: hidden;
  font-size: var(--text-2xl);
  font-weight: 700;
  letter-spacing: -0.03em;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.table-view__meta {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.table-view__badge {
  padding: 2px 8px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  font-family: var(--font-body);
  color: var(--ink-soft);
}

.table-view__actions {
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

.table-view__menu {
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

.table-view__menu button,
.table-view__menu-upload {
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  text-align: left;
  font-size: var(--text-sm);
  color: var(--ink);
  cursor: pointer;
}

.table-view__menu button:hover,
.table-view__menu-upload:hover {
  background: rgba(255, 255, 255, 0.8);
}

.table-view__toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
}

.table-view__filters {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.table-view__input {
  width: 160px;
  height: 36px;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: rgba(255, 255, 255, 0.82);
  font-size: var(--text-sm);
  outline: none;
}

.table-view__input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 4px rgba(47, 124, 246, 0.1);
}

.table-view__filter-btn {
  height: 36px;
  padding: 0 14px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.table-view__filter-btn:hover {
  color: var(--ink);
  background: rgba(255, 255, 255, 0.8);
}

.table-view__warning {
  font-size: var(--text-xs);
  color: #b45309;
}

.table-view__chips {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.filter-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 26px;
  padding: 0 4px 0 10px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  background: rgba(255, 255, 255, 0.75);
  font-size: 11px;
}

.filter-chip__label {
  color: var(--ink-faint);
}

.filter-chip__value {
  color: var(--ink);
}

.filter-chip__remove {
  display: grid;
  width: 18px;
  height: 18px;
  place-items: center;
  border-radius: 50%;
  color: var(--ink-faint);
}

.filter-chip__remove:hover {
  background: rgba(229, 72, 77, 0.08);
  color: var(--danger);
}

@media (max-width: 767px) {
  .table-view__head {
    align-items: flex-start;
  }

  .table-view__title {
    font-size: var(--text-xl);
  }

  .table-view__actions {
    width: 100%;
  }

  .table-view__actions .button {
    flex: 1;
    justify-content: center;
  }

  .table-view__input {
    width: 100%;
  }

  .table-view__filters {
    width: 100%;
  }
}

.table-view__pager {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-2);
}

.table-view__page-btn {
  height: 34px;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.table-view__page-btn:disabled {
  opacity: 0.4;
}

.table-view__page-num {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.attachment-overlay {
  position: fixed;
  inset: 0;
  z-index: 110;
  display: grid;
  place-items: center;
  padding: var(--space-4);
  background: rgba(11, 27, 51, 0.22);
  backdrop-filter: blur(2px);
}

.attachment-panel {
  width: min(440px, 100%);
  padding: var(--space-5);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  background: var(--glass-strong);
  box-shadow: var(--shadow-3);
  backdrop-filter: blur(24px);
}

.attachment-panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.attachment-panel__head h2 {
  font-size: var(--text-lg);
  font-weight: 700;
}

.attachment-panel__close {
  display: grid;
  width: 32px;
  height: 32px;
  place-items: center;
  border-radius: var(--radius-sm);
  color: var(--ink-soft);
}

.attachment-panel__close svg {
  width: 16px;
  height: 16px;
}

.attachment-panel__list {
  margin-top: var(--space-3);
}

.attachment-panel__item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: 10px 0;
  border-bottom: 1px solid var(--line);
  font-size: var(--text-sm);
}

.attachment-panel__name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attachment-panel__size {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.attachment-panel__remove {
  font-size: var(--text-xs);
  color: var(--danger);
}

.attachment-panel__download {
  font-size: var(--text-xs);
  color: var(--accent);
}

.attachment-panel__empty {
  padding: var(--space-4) 0;
  font-size: var(--text-sm);
  color: var(--ink-faint);
}

.attachment-panel__upload {
  display: inline-flex;
  height: 36px;
  align-items: center;
  margin-top: var(--space-4);
  padding: 0 14px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--accent);
  cursor: pointer;
}
</style>
