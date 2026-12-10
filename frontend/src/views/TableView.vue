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
          <button type="button" role="menuitem" @click="run(() => exportData(true))">
            导出含附件（ZIP）
          </button>
          <button
            v-if="canEdit"
            type="button"
            role="menuitem"
            @click="run(downloadTemplate)"
          >
            下载导入模板
          </button>
          <label v-if="canEdit" class="table-view__menu-upload">
            导入数据
            <input type="file" accept=".xlsx,.csv" class="sr-only" @change="onImport" />
          </label>
        </div>
      </div>
    </header>

    <div
      v-if="importError"
      class="table-view__import-error"
      data-test="import-error"
      role="alert"
    >
      <div class="table-view__import-error-copy">
        <strong>导入失败</strong>
        <span>{{ importError.message }}</span>
      </div>
      <button
        type="button"
        class="table-view__import-error-download"
        data-test="import-error-download"
        @click="downloadImportReport"
      >
        下载错误报告
      </button>
      <button
        type="button"
        class="table-view__import-error-close"
        aria-label="关闭导入错误提示"
        @click="importError = null"
      >
        ×
      </button>
    </div>

    <div class="table-view__toolbar" data-test="filter-toolbar">
      <div class="table-view__filter-summary">
        <button
          type="button"
          class="table-view__filter-toggle"
          data-test="filter-toggle"
          aria-controls="table-filter-panel"
          :aria-expanded="filterOpen"
          @click="filterOpen = !filterOpen"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path d="M4 6h16M7 12h10M10 18h4" />
          </svg>
          筛选
          <span
            v-if="activeFilters.length"
            class="table-view__filter-count"
            data-test="filter-count"
          >
            {{ activeFilters.length }}
          </span>
        </button>

        <div v-if="activeFilters.length" class="table-view__chip-group">
          <div
            ref="chipsRef"
            class="table-view__chips"
            :class="{ 'is-clamped': !chipsExpanded }"
            data-test="active-filters"
          >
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
          <button
            v-if="chipOverflow"
            type="button"
            class="table-view__chip-toggle"
            :aria-expanded="chipsExpanded"
            @click="toggleChips"
          >
            {{ chipsExpanded ? '收起条件' : `还有 ${hiddenChipCount} 个条件` }}
          </button>
        </div>
      </div>
    </div>

    <Transition name="table-filter">
      <div
        v-if="filterOpen"
        id="table-filter-panel"
        class="table-view__filter-panel"
        data-test="filter-panel"
      >
        <div class="table-view__filter-grid">
          <label
            v-for="field in searchableFields"
            :key="field.name"
            class="table-view__filter-field"
          >
            <span class="table-view__filter-label">{{ field.display_name }}</span>
            <input
              v-model="filterInputs[field.name]"
              class="table-view__input"
              :placeholder="field.display_name"
              :aria-label="`筛选${field.display_name}`"
              @keyup.enter="applyFilters"
            />
          </label>
        </div>
        <div class="table-view__filter-foot">
          <span v-if="store.total > 50000" class="table-view__warning">建议增加筛选</span>
          <button
            type="button"
            class="table-view__filter-btn"
            data-test="filter-clear"
            @click="clearFilters"
          >
            清空
          </button>
          <button
            type="button"
            class="table-view__filter-btn table-view__filter-btn--primary"
            data-test="filter-apply"
            @click="applyFiltersAndClose"
          >
            应用
          </button>
        </div>
      </div>
    </Transition>

    <Transition name="selection-bar">
      <div
        v-if="selectedIds.size > 0"
        class="table-view__selection-bar"
        data-test="selection-bar"
      >
        <span class="table-view__selection-count" data-test="selection-count">
          已选 {{ selectedIds.size }} 行
        </span>
        <button
          type="button"
          class="table-view__selection-btn"
          data-test="selection-export"
          @click="exportSelected"
        >
          导出选中
        </button>
        <button
          v-if="canEdit"
          type="button"
          class="table-view__selection-btn is-danger"
          data-test="selection-delete"
          :disabled="deleting"
          @click="deleteSelected"
        >
          批量删除
        </button>
        <button
          type="button"
          class="table-view__selection-btn"
          data-test="selection-clear"
          @click="clearSelection"
        >
          清空选择
        </button>
      </div>
    </Transition>

    <EmptyState v-if="!store.loading && !store.rows.length && !loadError" text="暂无数据" />
    <DataTable
      v-else
      :fields="displayFields"
      :rows="store.rows"
      :selected-ids="selectedIdList"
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
      @select-row="selectRow"
      @select-page="selectPage"
    />

    <div class="table-view__pager" data-test="table-pager">
      <span class="table-view__total">共 {{ store.total }} 行</span>
      <label class="table-view__page-size">
        <span>每页</span>
        <select
          :value="store.pageSize"
          data-test="page-size"
          aria-label="每页条数"
          @change="changePageSize"
        >
          <option v-for="size in PAGE_SIZES" :key="size" :value="size">{{ size }}</option>
        </select>
        <span>条</span>
      </label>
      <div class="table-view__pager-nav">
        <button
          type="button"
          class="table-view__page-btn"
          :disabled="store.page <= 1"
          @click="store.goPage(tableId, store.page - 1)"
        >
          上一页
        </button>
        <span class="table-view__page-num">
          {{ store.page }} / {{ pageCount }}
        </span>
        <button
          type="button"
          class="table-view__page-btn"
          :disabled="store.page >= pageCount"
          @click="store.goPage(tableId, store.page + 1)"
        >
          下一页
        </button>
      </div>
    </div>

    <RowDrawer
      :visible="editor.visible"
      :fields="editableFields"
      :attachment-fields="attachmentFields"
      :row="editor.row"
      :saving="editor.saving"
      :attachments="editor.attachments"
      :can-edit="canEdit"
      :row-saved="editor.rowSaved"
      :uploading="editor.uploading"
      @close="editor.visible = false"
      @submit="saveRow"
      @attachment-upload="uploadRowAttachment"
      @attachment-remove="removeRowAttachment"
      @attachment-download="downloadRowAttachment"
    />

    <AttachmentPanel
      :visible="attachmentPanel.visible"
      :items="attachmentPanel.items"
      :can-edit="canEdit"
      :slot-label="attachmentSlotLabel"
      :thumbnails="attachmentPanel.thumbnails"
      :uploading="attachmentPanel.uploading"
      @close="attachmentPanel.visible = false"
      @download="downloadAttachment"
      @remove="removeAttachment"
      @upload="uploadAttachment"
    />

    <ConflictDialog
      :visible="conflict.visible"
      :message="conflict.message"
      @overwrite="overwrite"
      @reload="reloadAfterConflict"
    />
  </div>
</template>

<script setup>
import {
  computed,
  nextTick,
  onBeforeUnmount,
  onMounted,
  reactive,
  ref,
  watch,
} from 'vue'
import { useRouter } from 'vue-router'
import { tablesApi } from '../api/tables'
import { errorMessage, saveBlob } from '../api/client'
import { permissionLabel as toPermissionLabel } from '../utils/permission'
import { useTableStore } from '../store/table'
import { useUiStore } from '../store/ui'
import DataTable from '../components/DataTable.vue'
import RowDrawer from '../components/RowDrawer.vue'
import EmptyState from '../components/EmptyState.vue'
import ConflictDialog from '../components/ConflictDialog.vue'
import AttachmentPanel from '../components/AttachmentPanel.vue'

// 表数据页：分页、排序、筛选、行编辑、附件与导入导出
const props = defineProps({ tableId: { type: String, required: true } })
const router = useRouter()
const store = useTableStore()
const ui = useUiStore()
const filterInputs = reactive({})
const loadError = ref('')
// 跨页选中集合：翻页、排序、筛选不自动清空，切换表格时清空
const selectedIds = ref(new Set())
// 传给 DataTable 的数组视图，避免模板直接传 Set
const selectedIdList = computed(() => Array.from(selectedIds.value))
// 批量删除请求进行中，短路重复点击
const deleting = ref(false)
const moreOpen = ref(false)
const importError = ref(null)
const filterOpen = ref(false)
const chipsExpanded = ref(false)
const chipOverflow = ref(false)
const hiddenChipCount = ref(0)
const chipsRef = ref(null)
let chipsObserver = null

const IMPORT_REPORT_MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
const PAGE_SIZES = [20, 50, 100, 500]

const editor = reactive({
  visible: false,
  row: null,
  saving: false,
  // 新增行保存成功后置 true，抽屉保持打开并展开附件区
  rowSaved: false,
  attachments: {},
  uploading: false,
})

const attachmentPanel = reactive({
  visible: false,
  row: null,
  field: null,
  items: [],
  uploading: false,
  thumbnails: {},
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
// 附件字段单独传给抽屉，用于上传时选择归属
const attachmentFields = computed(() =>
  (store.meta?.fields || []).filter((field) => field.field_type === 'attachment')
)
// 没有附件字段时补一个虚拟“附件”列，让默认槽位有稳定入口
const displayFields = computed(() => {
  const fields = store.meta?.fields || []
  if (attachmentFields.value.length) return fields
  return [
    ...fields,
    {
      id: 'default',
      name: '_attachments',
      display_name: '附件',
      field_type: 'attachment',
      is_virtual: true,
    },
  ]
})
// 面板标题后缀：虚拟列显示“默认”，附件字段显示字段名
const attachmentSlotLabel = computed(() => {
  const field = attachmentPanel.field
  if (!field || field.is_virtual) return '默认'
  return field.display_name || ''
})
const searchableFields = computed(() =>
  (store.meta?.fields || []).filter((field) =>
    ['text', 'textarea', 'select'].includes(field.field_type)
  )
)
const permissionLabel = computed(() => toPermissionLabel(store.meta?.permission))
const pageCount = computed(() => (
  Math.max(1, Math.ceil(store.total / store.pageSize))
))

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

/**
 * 切换单行选中态。
 *
 * @param {number} id 行主键
 * @param {boolean} checked 是否选中
 * @returns {void}
 */
function selectRow(id, checked) {
  if (checked) {
    selectedIds.value.add(id)
  } else {
    selectedIds.value.delete(id)
  }
}

/**
 * 全选/取消当前页：只增删当前页 id，其他页已选保留。
 *
 * @param {boolean} checked 是否全选当前页
 * @returns {void}
 */
function selectPage(checked) {
  store.rows.forEach((row) => {
    if (checked) {
      selectedIds.value.add(row.id)
    } else {
      selectedIds.value.delete(row.id)
    }
  })
}

// 清空所有选中
function clearSelection() {
  selectedIds.value.clear()
}

/**
 * 导出当前选中行。
 *
 * 复用整表导出入口，由 exportData 根据选中集合切换到 ids 模式。
 *
 * @returns {Promise<void>}
 */
async function exportSelected() {
  await exportData(false)
}

/**
 * 批量删除选中行。
 *
 * 选中行全部在当前页时可准确汇总附件数；存在跨页选中时附件数无法得知，
 * 确认文案只提示附件会一并删除。成功后清空选择并刷新当前页。
 *
 * @returns {Promise<void>}
 */
async function deleteSelected() {
  if (deleting.value) return
  const ids = Array.from(selectedIds.value).map(Number)
  if (!ids.length) return

  deleting.value = true
  try {
    const currentPageRows = store.rows.filter((row) => ids.includes(row.id))
    const allOnCurrentPage = currentPageRows.length === ids.length
    let message = `删除后不可恢复，选中的 ${ids.length} 行及其附件会一并删除，如有需要，请先下载保存`
    if (allOnCurrentPage) {
      const attachmentCount = currentPageRows.reduce(
        (total, row) => total + countRowAttachments(row),
        0,
      )
      message = `删除后不可恢复，选中的 ${ids.length} 行共 ${attachmentCount} 个附件也会一并删除，如有需要，请先下载保存`
    }

    const confirmed = await ui.confirm({
      title: '批量删除',
      message,
      confirmText: '删除',
      danger: true,
    })
    if (!confirmed) return

    let result
    try {
      const response = await tablesApi.batchDeleteRows(props.tableId, ids)
      result = response?.data || {}
    } catch (error) {
      ui.toast(errorMessage(error, '批量删除失败'), 'error')
      return
    }

    const deletedRows = Number(result.deleted_rows || 0)
    const deletedAttachments = Number(result.deleted_attachments || 0)
    const missing = Array.isArray(result.missing) ? result.missing : []
    selectedIds.value.clear()
    const missingHint = missing.length ? `；${missing.length} 行已不存在` : ''
    ui.toast(
      `已删除 ${deletedRows} 行，清理 ${deletedAttachments} 个附件${missingHint}`,
      'success',
    )
    try {
      await store.loadRows(props.tableId)
    } catch {
      ui.toast('批量删除已完成，但列表刷新失败，请手动刷新', 'error')
    }
  } finally {
    deleting.value = false
  }
}

// 应用筛选
function applyFilters() {
  const filters = Object.fromEntries(
    Object.entries(filterInputs).filter(([, value]) => value)
  )
  store.applyFilters(props.tableId, filters)
}

// 应用筛选后收起面板，已生效条件仍保留在 chips 中
function applyFiltersAndClose() {
  applyFilters()
  filterOpen.value = false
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

/**
 * 测量 chips 是否超过两行，并统计被折叠的条件数量。
 *
 * 使用 offsetTop 分组而不是写死个数，避免不同屏宽下误判。
 *
 * @returns {void}
 */
function measureChipOverflow() {
  const container = chipsRef.value
  if (!container) {
    chipOverflow.value = false
    hiddenChipCount.value = 0
    return
  }
  const chips = Array.from(container.children)
  const tops = [...new Set(chips.map((chip) => chip.offsetTop))].sort(
    (left, right) => left - right,
  )
  if (tops.length <= 2) {
    chipOverflow.value = false
    hiddenChipCount.value = 0
    return
  }
  const thirdRowTop = tops[2]
  chipOverflow.value = true
  hiddenChipCount.value = chips.filter(
    (chip) => chip.offsetTop >= thirdRowTop,
  ).length
}

// 等 DOM 更新后再测量，确保 chips 已按当前屏宽完成换行
function scheduleChipMeasurement() {
  nextTick(measureChipOverflow)
}

// 切换 chips 展开状态
function toggleChips() {
  chipsExpanded.value = !chipsExpanded.value
}

// 打开行编辑器
function openEditor(row = null) {
  editor.row = row
  // 仅“本次新增行保存成功”才进入完成态；编辑已有行仍需保留“保存”
  editor.rowSaved = false
  editor.attachments = {}
  editor.visible = true
  if (row?.id) loadRowAttachments(row.id)
}

/**
 * 读取某行的附件并按槽位分组。
 *
 * 默认槽位在接口里是字符串键 default；附件字段是字段 ID 字符串。
 *
 * @param {number} rowId 行主键
 * @returns {Promise<void>}
 */
async function loadRowAttachments(rowId) {
  try {
    const response = await tablesApi.attachments(props.tableId, rowId)
    editor.attachments = response.data.attachments || {}
  } catch (error) {
    ui.toast(errorMessage(error, '加载附件失败'), 'error')
  }
}

/**
 * 在行抽屉里上传附件。
 *
 * @param {{file: File, fieldId: string|null}} payload 文件与槽位
 * @returns {Promise<void>}
 */
async function uploadRowAttachment({ file, fieldId }) {
  if (!editor.row?.id) return
  editor.uploading = true
  try {
    await tablesApi.uploadAttachment(
      props.tableId, editor.row.id, fieldId, file
    )
    await loadRowAttachments(editor.row.id)
    await store.loadRows(props.tableId)
    ui.toast('附件已上传', 'success')
  } catch (error) {
    ui.toast(errorMessage(error, '上传失败'), 'error')
  } finally {
    editor.uploading = false
  }
}

/**
 * 在行抽屉里删除附件。
 *
 * @param {{id: number, filename: string}} item 附件
 * @returns {Promise<void>}
 */
async function removeRowAttachment(item) {
  if (!editor.row?.id) return
  const confirmed = await ui.confirm({
    title: '删除附件',
    message: `确定删除“${item.filename}”？`,
    confirmText: '删除',
    danger: true,
  })
  if (!confirmed) return
  try {
    await tablesApi.deleteAttachment(props.tableId, editor.row.id, item.id)
    await loadRowAttachments(editor.row.id)
    await store.loadRows(props.tableId)
  } catch (error) {
    ui.toast(errorMessage(error, '删除失败'), 'error')
  }
}

/**
 * 在行抽屉里下载附件。
 *
 * @param {{id: number, filename: string}} item 附件
 * @returns {Promise<void>}
 */
async function downloadRowAttachment(item) {
  if (!editor.row?.id) return
  try {
    const blob = await tablesApi.downloadAttachment(
      props.tableId, editor.row.id, item.id
    )
    saveBlob(blob, item.filename || 'attachment')
  } catch (error) {
    ui.toast(errorMessage(error, '下载失败'), 'error')
  }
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
      editor.visible = false
      await store.loadRows(props.tableId)
    } else {
      // 新增行保存后不关闭抽屉：立刻展开附件区，用户可直接上传附件
      const response = await tablesApi.createRow(props.tableId, values)
      editor.row = response.data.row
      editor.rowSaved = true
      await store.loadRows(props.tableId)
      await loadRowAttachments(editor.row.id)
    }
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

/**
 * 汇总一行在各附件槽位里的附件总数。
 *
 * 默认槽位在行数据里是 `_attachments`，附件字段按字段名直接挂数组；
 * 两者都计入，避免删除确认漏报。
 *
 * @param {object} row 行数据
 * @returns {number} 附件总数
 */
function countRowAttachments(row) {
  if (!row) return 0
  const fields = store.meta?.fields || []
  const slots = [
    row._attachments || [],
    ...fields
      .filter((field) => field.field_type === 'attachment')
      .map((field) => row[field.name] || []),
  ]
  return slots.reduce((total, items) => total + items.length, 0)
}

// 删除行
async function removeRow(row) {
  const attachmentCount = countRowAttachments(row)
  const confirmed = await ui.confirm({
    title: '删除行',
    message: `删除后不可恢复，该行的 ${attachmentCount} 个附件也会一并删除，如有需要，请先下载保存`,
    confirmText: '删除',
    danger: true,
  })
  if (!confirmed) return
  try {
    await tablesApi.deleteRow(props.tableId, row.id)
    selectedIds.value.delete(row.id)
    await store.loadRows(props.tableId)
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

// 打开附件面板
async function openAttachments({ row, field }) {
  try {
    revokeThumbnails()
    const response = await tablesApi.attachments(props.tableId, row.id)
    attachmentPanel.row = row
    attachmentPanel.field = field
    // 虚拟列与默认槽位都用字符串键 default
    const key = field?.is_virtual ? 'default' : String(field?.id)
    attachmentPanel.items = response.data.attachments[key] || []
    attachmentPanel.visible = true
    loadThumbnails(attachmentPanel.items)
  } catch (error) {
    ui.toast(errorMessage(error, '加载附件失败'), 'error')
  }
}

/**
 * 为图片附件预取缩略图 Blob，生成 object URL。
 *
 * `<img>` 不会带 Authorization 头，必须走带鉴权的下载接口。
 *
 * @param {Array} items 附件列表
 * @returns {Promise<void>}
 */
async function loadThumbnails(items) {
  revokeThumbnails()
  const imageItems = items.filter((item) => (
    /^image\/(png|jpe?g|gif|webp)$/i.test(item.mime || '')
  ))
  await Promise.all(imageItems.map(async (item) => {
    try {
      const blob = await tablesApi.downloadAttachment(
        props.tableId, attachmentPanel.row.id, item.id
      )
      attachmentPanel.thumbnails[item.id] = URL.createObjectURL(blob)
    } catch {
      // 缩略图失败不影响列表，保留文件名
    }
  }))
}

/**
 * 释放缩略图 object URL，避免内存泄漏。
 *
 * @returns {void}
 */
function revokeThumbnails() {
  Object.values(attachmentPanel.thumbnails).forEach((url) => {
    URL.revokeObjectURL(url)
  })
  attachmentPanel.thumbnails = {}
}

// 上传附件
async function uploadAttachment(event) {
  const file = event.target.files?.[0]
  if (!file) return
  attachmentPanel.uploading = true
  try {
    await tablesApi.uploadAttachment(
      props.tableId,
      attachmentPanel.row.id,
      attachmentPanel.field?.is_virtual ? null : attachmentPanel.field?.id,
      file
    )
    event.target.value = ''
    await openAttachments(attachmentPanel)
    await store.loadRows(props.tableId)
  } catch (error) {
    ui.toast(errorMessage(error, '上传失败'), 'error')
  } finally {
    attachmentPanel.uploading = false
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

// 下载当前表的导入模板（表头与字段显示名一致，避免"表头对不上"）
async function downloadTemplate() {
  if (!canEdit.value) return
  try {
    const { blob, headers } = await tablesApi.templateBlob(props.tableId, {
      format: 'xlsx',
      sample: 1,
    })
    const name = `${store.meta?.display_name || '资料表'}_导入模板.xlsx`
    saveBlob(blob, name)
    ui.toast('模板已下载，按表头填写后再导入', 'success')
    const note = decodeHeaderValue(headers, 'x-template-note')
    if (note) ui.toast(note, 'info')
  } catch (error) {
    ui.toast(errorMessage(error, '模板下载失败'), 'error')
  }
}

/**
 * 解码后端 percent-encoded 的自定义响应头。
 *
 * HTTP 头只能是 latin-1，后端把中文提示编码为 ASCII；解码失败时静默返回空串，
 * 不能因为提示异常影响文件下载。
 *
 * @param {object} headers axios 响应头
 * @param {string} name 响应头名称（小写）
 * @returns {string} 解码后的提示；无提示或解码失败时为空串
 */
function decodeHeaderValue(headers, name) {
  const raw = headers?.[name]
  if (!raw) return ''
  try {
    return decodeURIComponent(raw)
  } catch {
    return ''
  }
}

/**
 * 把文件名片段中的 Windows 非法字符替换为下划线。
 *
 * @param {string} value 原始文件名片段
 * @returns {string} 可安全用于下载文件名的片段
 */
function sanitizeFilenamePart(value) {
  return String(value)
    .replace(/[<>:"/\\|?*\u0000-\u001F]/g, '_')
    .replace(/[. ]+$/g, '')
    .trim() || '资料表'
}

/**
 * 把日期格式化为 YYYYMMDD-HHmmss，用于错误报告文件名。
 *
 * @param {Date} [date] 待格式化的时间
 * @returns {string} 紧凑时间戳
 */
function formatTimestamp(date = new Date()) {
  const pad = (value) => String(value).padStart(2, '0')
  return [
    date.getFullYear(),
    pad(date.getMonth() + 1),
    pad(date.getDate()),
  ].join('') + '-' + [
    pad(date.getHours()),
    pad(date.getMinutes()),
    pad(date.getSeconds()),
  ].join('')
}

/**
 * 把后端返回的 base64 报告解码为 Blob，避免引入第三方库。
 *
 * @param {string} encoded base64 内容
 * @param {string} mimeType Blob 的 MIME 类型
 * @returns {Blob} 二进制报告
 */
function base64ToBlob(encoded, mimeType) {
  const binary = atob(encoded)
  const bytes = new Uint8Array(binary.length)
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index)
  }
  return new Blob([bytes], { type: mimeType })
}

// 下载后端随 400 响应返回的导入错误报告
function downloadImportReport() {
  const report = importError.value?.report
  if (!report) return
  try {
    const name = sanitizeFilenamePart(store.meta?.display_name || '资料表')
    const blob = base64ToBlob(report, IMPORT_REPORT_MIME)
    saveBlob(blob, `导入错误_${name}_${formatTimestamp()}.xlsx`)
  } catch (error) {
    ui.toast('错误报告下载失败', 'error')
  }
}

// 导入数据
async function onImport(event) {
  const file = event.target.files?.[0]
  if (!file) return
  moreOpen.value = false
  importError.value = null
  try {
    const result = await tablesApi.importRows(props.tableId, file)
    importError.value = null
    await store.loadRows(props.tableId)
    const sheet = result?.data?.sheet
    // 多 sheet 时明确告知读了哪一张，避免"我明明改的是第二张"的误解
    ui.toast(
      sheet ? `导入成功（工作表：${sheet}）` : '导入成功',
      'success',
    )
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
    // 校验失败时后端会在 error 里给出「第 N 行「列」原因」摘要；
    // 若只有笼统文案，则补一句指引，避免用户只看到"导入失败"。
    const message = errorMessage(error, '导入失败')
    const hint = error.response?.status === 400
      ? '（可先点「下载导入模板」按表头填写）'
      : ''
    if (detail?.report) {
      importError.value = { message, report: detail.report }
    }
    ui.toast(`${message}${hint}`, 'error')
  } finally {
    event.target.value = ''
  }
}

// 导出数据：先带鉴权取回 Blob，再触发本地下载
async function exportData(includeAttachments) {
  const selectedCount = selectedIds.value.size
  const params = { format: 'xlsx' }
  if (includeAttachments) params.include_attachments = 'true'
  if (store.sortBy) params.sort_by = store.sortBy
  params.sort_dir = store.sortDir
  if (selectedCount > 0) {
    // 后端要求逗号分隔字符串；数组会被 axios 序列化为 ids[]，导致筛选失效
    params.ids = Array.from(selectedIds.value).map(Number).join(',')
  } else {
    Object.assign(params, store.filters)
  }
  const label = includeAttachments ? '导出含附件' : '导出'
  try {
    const { blob, headers } = await tablesApi.exportBlobWithMeta(
      props.tableId, params,
    )
    const rows = headers['x-export-rows']
    const hint = decodeHeaderValue(headers, 'x-export-hint')
    // Content-Type 是后端实际容器的权威信号；includeAttachments 用于兼容旧响应
    const contentType = String(headers['content-type'] || '')
    const isZip = contentType.includes('application/zip') || includeAttachments
    // 选中态必须校验后端实际导出行数：旧后端会忽略 ids 并整表导出，
    // 若直接保存文件并提示成功，用户会以为"导出选中"生效。
    if (selectedCount > 0 && rows !== undefined) {
      const exportedRows = Number(rows)
      if (!Number.isFinite(exportedRows) || exportedRows !== selectedCount) {
        ui.toast(
          `导出结果与选中行数不一致（选中 ${selectedCount} 行，实际 ${rows} 行），` +
          '请刷新页面后重试',
          'error',
        )
        return
      }
    }
    const name = `${store.meta?.display_name || '资料表'}.${isZip ? 'zip' : 'xlsx'}`
    saveBlob(blob, name)
    if (selectedCount > 0) {
      const suffix = isZip ? '；ZIP 内含 Excel 与附件' : ''
      ui.toast(`已导出选中 ${selectedCount} 行${suffix}`, 'success')
      return
    }
    // 大数据量时后端会给出提示，这里一并展示，避免用户以为导出"没反应"
    if (hint) {
      const suffix = isZip ? '；ZIP 内含 Excel 与附件' : ''
      ui.toast(`${label}完成：${hint}${suffix}`, 'success')
    } else if (rows) {
      const suffix = isZip ? '；ZIP 内含 Excel 与附件' : ''
      ui.toast(`${label}完成，共 ${rows} 行${suffix}`, 'success')
    } else if (isZip) {
      ui.toast(`${label}完成：ZIP 内含 Excel 与附件`, 'success')
    }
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

watch(() => activeFilters.value.length, () => {
  chipsExpanded.value = false
  scheduleChipMeasurement()
})

// 同一路由组件复用：从一张表切到另一张表时必须清空旧状态并重新加载
watch(() => props.tableId, (nextId, previousId) => {
  if (!nextId || nextId === previousId) return
  store.reset()
  selectedIds.value.clear()
  filterOpen.value = false
  chipsExpanded.value = false
  Object.keys(filterInputs).forEach((key) => delete filterInputs[key])
  load()
})

// 切换每页条数：回到第一页并重新取数
function changePageSize(event) {
  const size = Number(event.target.value)
  if (!PAGE_SIZES.includes(size)) return
  store.setPageSize(props.tableId, size)
}

watch(chipsRef, (element) => {
  chipsObserver?.disconnect()
  chipsObserver = null
  if (element && typeof ResizeObserver !== 'undefined') {
    chipsObserver = new ResizeObserver(scheduleChipMeasurement)
    chipsObserver.observe(element)
  }
  scheduleChipMeasurement()
})

onMounted(() => {
  document.addEventListener('click', onDocumentClick)
  window.addEventListener('resize', scheduleChipMeasurement)
  load()
})
onBeforeUnmount(() => {
  document.removeEventListener('click', onDocumentClick)
  window.removeEventListener('resize', scheduleChipMeasurement)
  chipsObserver?.disconnect()
  revokeThumbnails()
})
</script>

<style scoped>
.table-view {
  display: flex;
  height: 100%;
  min-height: 0;
  flex-direction: column;
  gap: var(--space-4);
}

.table-view :deep(.data-table) {
  flex: 1;
  min-height: 0;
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
  font-weight: 600;
  letter-spacing: -0.01em;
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
  border-radius: var(--radius-xs);
  background: var(--paper-sunken);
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
  color: var(--paper-raised);
}

.button--primary:hover {
  background: var(--accent-strong);
}

.button--ghost {
  border: 1px solid var(--line-strong);
  background: transparent;
  color: var(--ink);
}

.button--ghost:hover {
  color: var(--ink);
  background: var(--paper-sunken);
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
  border: 1px solid var(--rule);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  box-shadow: var(--shadow-2);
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
  background: var(--accent-soft);
}

.table-view__toolbar {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
  min-height: 36px;
}

.table-view__selection-bar {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  padding: 8px 12px;
  border: 1px solid var(--accent);
  border-radius: var(--radius-sm);
  background: var(--accent-soft);
}

.table-view__selection-count {
  margin-right: auto;
  font-family: var(--font-mono);
  font-size: var(--text-sm);
  color: var(--accent-strong);
  white-space: nowrap;
}

.table-view__selection-btn {
  min-height: 44px;
  flex: none;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  font-size: var(--text-xs);
  color: var(--ink-soft);
  white-space: nowrap;
  transition:
    color var(--dur-fast) ease,
    border-color var(--dur-fast) ease,
    background-color var(--dur-fast) ease;
}

.table-view__selection-btn:hover {
  border-color: var(--accent);
  color: var(--accent-strong);
}

.table-view__selection-btn.is-danger {
  color: var(--danger);
}

.table-view__selection-btn.is-danger:hover {
  border-color: var(--danger-line-strong);
  background: var(--danger-soft);
}

.table-view__selection-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.selection-bar-enter-active,
.selection-bar-leave-active {
  transition:
    opacity 200ms var(--ease-out),
    transform 200ms var(--ease-out);
}

.selection-bar-enter-from,
.selection-bar-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

.table-view__import-error {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: 12px 14px;
  border: 1px solid var(--danger-line-strong);
  border-radius: var(--radius-sm);
  background: var(--danger-soft);
}

.table-view__import-error-copy {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 6px;
  font-size: var(--text-sm);
  color: var(--ink-soft);
}

.table-view__import-error-copy strong {
  color: var(--danger);
}

.table-view__import-error-download {
  height: 32px;
  padding: 0 12px;
  border: 1px solid var(--danger-line-emphasis);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--danger);
  white-space: nowrap;
}

.table-view__import-error-download:hover {
  background: var(--danger-soft);
}

.table-view__import-error-close {
  display: grid;
  width: 24px;
  height: 24px;
  flex: none;
  place-items: center;
  border-radius: 50%;
  color: var(--ink-faint);
}

.table-view__import-error-close:hover {
  background: var(--danger-soft);
  color: var(--danger);
}

.table-view__filter-summary {
  display: flex;
  min-width: 0;
  flex: 1;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.table-view__filter-toggle {
  display: inline-flex;
  height: 36px;
  flex: none;
  align-items: center;
  gap: 6px;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  font-size: var(--text-xs);
  color: var(--ink-soft);
  transition:
    color var(--dur-fast) ease,
    border-color var(--dur-fast) ease,
    background-color var(--dur-fast) ease;
}

.table-view__filter-toggle svg {
  width: 14px;
  height: 14px;
}

.table-view__filter-toggle:hover,
.table-view__filter-toggle[aria-expanded="true"] {
  border-color: var(--accent);
  background: var(--accent-soft);
  color: var(--accent-strong);
}

.table-view__filter-count {
  display: inline-grid;
  min-width: 18px;
  height: 18px;
  place-items: center;
  padding: 0 5px;
  border-radius: var(--radius-xs);
  background: var(--accent);
  font-family: var(--font-mono);
  font-size: 10px;
  line-height: 1;
  color: var(--paper-raised);
}

.table-view__filter-panel {
  display: flex;
  max-height: 40vh;
  flex-direction: column;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  box-shadow: var(--shadow-1);
}

.table-view__filter-grid {
  display: grid;
  min-height: 0;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-3);
  padding: var(--space-4);
  overflow-y: auto;
  overscroll-behavior: contain;
}

.table-view__filter-field {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 6px;
}

.table-view__filter-label {
  overflow: hidden;
  font-size: 11px;
  color: var(--ink-soft);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.table-view__filter-foot {
  display: flex;
  flex: none;
  justify-content: flex-end;
  gap: var(--space-2);
  padding: 10px var(--space-4);
  border-top: 1px solid var(--line);
  background: var(--paper-sunken);
}

.table-view__input {
  width: 100%;
  height: 36px;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  font-size: var(--text-sm);
  outline: none;
}

.table-view__input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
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
  background: var(--paper-sunken);
}

.table-view__filter-btn--primary {
  border-color: var(--accent);
  background: var(--accent);
  color: var(--paper-raised);
}

.table-view__filter-btn--primary:hover {
  background: var(--accent-strong);
  color: var(--paper-raised);
}

.table-view__warning {
  margin-right: auto;
  align-self: center;
  font-size: var(--text-xs);
  color: var(--warning);
}

.table-view__chip-group {
  display: flex;
  min-width: 0;
  flex: 1;
  align-items: flex-start;
  gap: 6px;
}

.table-view__chips {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-wrap: wrap;
  gap: 6px;
}

.table-view__chips.is-clamped {
  max-height: 58px;
  overflow: hidden;
}

.table-view__chip-toggle {
  flex: none;
  height: 26px;
  padding: 0 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--accent-strong);
  white-space: nowrap;
}

.table-view__chip-toggle:hover {
  background: var(--accent-soft);
}

.filter-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 26px;
  padding: 0 4px 0 10px;
  border: 1px solid var(--line);
  border-radius: var(--radius-xs);
  background: var(--paper-raised);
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
  background: var(--danger-soft);
  color: var(--danger);
}

.table-filter-enter-active,
.table-filter-leave-active {
  transition:
    opacity 180ms var(--ease-out),
    transform 180ms var(--ease-out);
}

.table-filter-enter-from,
.table-filter-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

@media (max-width: 767px) {
  .table-view {
    height: auto;
  }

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

  .table-view__filter-summary {
    width: 100%;
  }

  .table-view__filter-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .table-view__pager {
    justify-content: flex-start;
  }

  /* 375 档选中条必须换行：数量独占一行，操作按钮另起一行，避免横向溢出 */
  .table-view__selection-count {
    flex-basis: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  .table-filter-enter-active,
  .table-filter-leave-active,
  .selection-bar-enter-active,
  .selection-bar-leave-active {
    transition: none;
  }
}

.table-view__pager {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding-top: 2px;
}

.table-view__total {
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
  color: var(--ink-faint);
}

.table-view__page-size {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.table-view__page-size select {
  height: 30px;
  padding: 0 8px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-xs);
  background: var(--paper-raised);
  font-family: var(--font-mono);
  font-size: var(--text-xs);
  color: var(--ink);
}

.table-view__page-size select:focus-visible {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}

.table-view__pager-nav {
  display: flex;
  align-items: center;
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

</style>
