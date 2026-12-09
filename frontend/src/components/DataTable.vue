<template>
  <div class="data-table">
    <div v-if="loading" class="data-table__loading" aria-label="加载中">
      <div v-for="index in 5" :key="index" class="data-table__skeleton" />
    </div>

    <div v-else-if="error" class="data-table__error">
      <p>{{ error }}</p>
      <button type="button" class="data-table__retry" data-action="retry" @click="$emit('retry')">
        重试
      </button>
    </div>

    <div v-else class="data-table__scroll">
      <table>
        <thead>
          <tr>
            <th
              class="data-table__select-col data-table__sticky-left"
              scope="col"
              style="width: 44px"
            >
              <label class="data-table__check">
                <input
                  type="checkbox"
                  aria-label="全选本页"
                  :checked="allSelected"
                  :indeterminate="someSelected"
                  @change="onSelectPage"
                />
              </label>
            </th>
            <th
              v-for="field in fields"
              :key="field.name"
              :style="columnStyle(field)"
              :class="{
                'is-number': isNumber(field),
              }"
              scope="col"
            >
              <button
                type="button"
                class="data-table__sort"
                :aria-label="`按${field.display_name}排序`"
                @click="$emit('sort', field.name)"
              >
                {{ field.display_name }}
                <span v-if="sortBy === field.name">{{ sortDir === 'asc' ? '↑' : '↓' }}</span>
              </button>
            </th>
            <th
              v-if="canEdit"
              class="data-table__actions-head data-table__sticky-right"
              style="width: 112px"
              scope="col"
            >
              操作
            </th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(row, rowIndex) in rows"
            :key="row.id"
            class="row-hover"
            :class="{ 'is-selected': isRowSelected(row) }"
            :aria-selected="isRowSelected(row) ? 'true' : 'false'"
          >
            <td class="data-table__select-col data-table__sticky-left">
              <label class="data-table__check">
                <input
                  type="checkbox"
                  :aria-label="`选择第 ${rowIndex + 1} 行`"
                  :checked="isRowSelected(row)"
                  @change="onSelectRow(row, $event)"
                />
              </label>
            </td>
            <td
              v-for="field in fields"
              :key="field.name"
              :data-field="field.name"
              :class="{
                'is-number': isNumber(field),
              }"
            >
              <button
                v-if="field.field_type === 'attachment'"
                type="button"
                class="data-table__attachment"
                :class="{ 'is-empty': !(row[field.name] || []).length }"
                :aria-label="`${field.display_name}附件`"
                @click="$emit('attachments', { row, field })"
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                  <path d="M9 12.5l5.2-5.2a3 3 0 014.2 4.2l-6.4 6.4a5 5 0 01-7.1-7.1l6-6" />
                </svg>
                <span v-if="(row[field.name] || []).length">
                  {{ (row[field.name] || []).length }} 个附件
                </span>
                <span v-else>添加附件</span>
              </button>
              <span
                v-else
                class="data-table__cell-text"
                :title="cellTitle(row, field)"
              >
                <template v-if="field.field_type === 'bool'">
                  {{ boolLabel(row[field.name]) }}
                </template>
                <span
                  v-else-if="isBlank(row[field.name])"
                  data-empty="true"
                  class="data-table__empty"
                >
                  —
                </span>
                <template v-else>
                  {{ row[field.name] }}
                </template>
              </span>
            </td>
            <td
              v-if="canEdit"
              class="data-table__actions data-table__sticky-right"
            >
              <button type="button" data-action="edit" @click="$emit('edit', row)">编辑</button>
              <button
                type="button"
                class="is-danger"
                data-action="remove"
                @click="$emit('remove', row)"
              >
                删除
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

// 数据表：吸顶表头、数字右对齐、空值统一显示破折号
const props = defineProps({
  fields: { type: Array, default: () => [] },
  rows: { type: Array, default: () => [] },
  canEdit: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  sortBy: { type: String, default: null },
  sortDir: { type: String, default: 'asc' },
  selectedIds: { type: Array, default: () => [] },
})
const emit = defineEmits([
  'edit',
  'remove',
  'sort',
  'retry',
  'attachments',
  'select-row',
  'select-page',
])

// 当前页选中集合：跨页 id 不参与本页表头状态计算
const selectedSet = computed(() => new Set(props.selectedIds))

// 当前页已选行数
const pageSelectedCount = computed(() => (
  props.rows.filter((row) => selectedSet.value.has(row.id)).length
))

// 当前页是否全部选中
const allSelected = computed(() => (
  props.rows.length > 0 && pageSelectedCount.value === props.rows.length
))

// 当前页是否处于半选状态
const someSelected = computed(() => (
  pageSelectedCount.value > 0 && !allSelected.value
))

/**
 * 判断某行是否已选中。
 *
 * @param {object} row 行数据
 * @returns {boolean} 是否选中
 */
function isRowSelected(row) {
  return selectedSet.value.has(row.id)
}

/**
 * 表头复选框变化：只传递当前页的全选意图，由父组件决定增删范围。
 *
 * @param {Event} event 复选框 change 事件
 * @returns {void}
 */
function onSelectPage(event) {
  emit('select-page', event.target.checked)
}

/**
 * 行复选框变化：传递行 id 与勾选状态。
 *
 * @param {object} row 行数据
 * @param {Event} event 复选框 change 事件
 * @returns {void}
 */
function onSelectRow(row, event) {
  emit('select-row', row.id, event.target.checked)
}

// 数字列右对齐
function isNumber(field) {
  return ['int', 'decimal'].includes(field.field_type)
}

// 空值判定
function isBlank(value) {
  return value === null || value === undefined || value === ''
}

// 布尔值展示
function boolLabel(value) {
  if (value === true) return '是'
  if (value === false) return '否'
  return '—'
}

/**
 * 生成单元格的内层提示文本，保证省略号出现时仍可悬停查看完整值。
 *
 * @param {object} row 当前行数据
 * @param {object} field 字段定义
 * @returns {string} 完整展示文本
 */
function cellTitle(row, field) {
  if (field.field_type === 'attachment') {
    return `${(row[field.name] || []).length} 个附件`
  }
  if (field.field_type === 'bool') return boolLabel(row[field.name])
  if (isBlank(row[field.name])) return '空值'
  return String(row[field.name])
}

/**
 * 按字段类型给紧凑列固定宽度，文本列保持自适应吸收剩余空间。
 *
 * 这样可以避免浏览器把每一列平均拉宽，导致表格在宽屏上松散失衡。
 *
 * @param {object} field 字段定义
 * @returns {object|undefined} 列宽样式；文本类列返回 undefined
 */
function columnStyle(field) {
  const widths = {
    int: '96px',
    decimal: '112px',
    bool: '76px',
    date: '120px',
    datetime: '156px',
    attachment: '96px',
    select: '132px',
  }
  return widths[field.field_type] ? { width: widths[field.field_type] } : undefined
}
</script>

<style scoped>
.data-table {
  display: flex;
  min-height: 0;
  flex-direction: column;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  overflow: hidden;
}

.data-table__scroll {
  min-height: 0;
  flex: 1;
  overflow: auto;
}

table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
  font-size: var(--text-sm);
}

thead {
  position: sticky;
  top: 0;
  z-index: 3;
  background: var(--paper-sunken);
}

th {
  position: relative;
  z-index: 3;
  height: 38px;
  padding: 0 14px;
  border-bottom: 1px solid var(--line);
  text-align: left;
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
  font-weight: 500;
  letter-spacing: 0.08em;
  color: var(--ink-soft);
  white-space: nowrap;
  text-transform: uppercase;
}

th.is-number {
  text-align: right;
}

.data-table__sort {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: inherit;
  font: inherit;
}

.data-table__sort:hover {
  color: var(--accent);
}

td {
  position: relative;
  z-index: 1;
  height: 44px;
  padding: 0 14px;
  border-bottom: 1px solid var(--line);
  color: var(--ink);
  white-space: nowrap;
}

.data-table__select-col {
  width: 44px;
  min-width: 44px;
  max-width: 44px;
  padding: 0;
  text-align: center;
}

.data-table__check {
  display: grid;
  width: 44px;
  height: 44px;
  place-items: center;
  cursor: pointer;
}

.data-table__check input {
  width: 18px;
  height: 18px;
  margin: 0;
  accent-color: var(--accent);
  cursor: pointer;
}

.data-table__check input:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.data-table__cell-text {
  display: inline-block;
  max-width: 240px;
  overflow: hidden;
  text-overflow: ellipsis;
  vertical-align: middle;
  white-space: nowrap;
}

tbody tr:nth-child(even) {
  background: transparent;
}

tbody tr:hover {
  background: var(--paper-hover);
}

.data-table__sticky-left,
.data-table__sticky-right {
  z-index: 2;
}

th.data-table__sticky-left,
th.data-table__sticky-right {
  z-index: 4;
  background: var(--paper-sunken);
}

td.data-table__sticky-left,
td.data-table__sticky-right {
  background: var(--paper-raised);
}

.data-table__sticky-left {
  position: sticky;
  left: 0;
  box-shadow: 1px 0 0 var(--line);
}

.data-table__sticky-right {
  position: sticky;
  right: 0;
  box-shadow: -1px 0 0 var(--line);
}

tbody tr:nth-child(even) td.data-table__sticky-left,
tbody tr:nth-child(even) td.data-table__sticky-right {
  background: var(--paper-raised);
}

tbody tr:hover td.data-table__sticky-left,
tbody tr:hover td.data-table__sticky-right {
  background: var(--paper-hover);
}

tbody tr.is-selected {
  background: var(--accent-soft);
}

tbody tr.is-selected td {
  background: var(--accent-soft);
}

/* 粘性列会盖住横向滚动的内容，必须用不透明底色叠加选中色，避免底层文本透出 */
tbody tr.is-selected td.data-table__sticky-left,
tbody tr.is-selected td.data-table__sticky-right {
  background-color: var(--paper-raised);
  background-image: linear-gradient(var(--accent-soft), var(--accent-soft));
}

tbody tr.is-selected:hover td {
  background: var(--accent-soft);
}

tbody tr.is-selected:hover td.data-table__sticky-left,
tbody tr.is-selected:hover td.data-table__sticky-right {
  background-color: var(--paper-hover);
  background-image: linear-gradient(var(--accent-soft), var(--accent-soft));
}

tbody tr:last-child td {
  border-bottom: 0;
}

td.is-number {
  text-align: right;
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
}

.data-table__empty {
  color: var(--ink-faint);
}

.data-table__attachment {
  display: inline-flex;
  min-height: 44px;
  align-items: center;
  gap: 5px;
  padding: 0 8px;
  border-radius: var(--radius-xs);
  color: var(--accent);
  font-size: var(--text-xs);
  font-family: var(--font-mono);
}

.data-table__attachment svg {
  width: 14px;
  height: 14px;
  flex: none;
}

.data-table__attachment.is-empty {
  border: 1px dashed var(--line-strong);
  font-family: var(--font-sans);
}

.data-table__attachment:hover {
  background: var(--accent-soft);
}

.data-table__attachment:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
.data-table__actions-head {
  text-align: right;
}

.data-table__actions {
  text-align: right;
}

.data-table__actions button {
  min-height: 32px;
  padding: 6px 8px;
  font-size: var(--text-xs);
  color: var(--accent);
  border-radius: var(--radius-sm);
  transition:
    color var(--dur-fast) ease,
    background-color var(--dur-fast) ease;
}

.data-table__actions button.is-danger {
  color: var(--danger);
}

.data-table__actions button:hover {
  background: var(--accent-soft);
}

.data-table__actions button.is-danger:hover {
  background: var(--danger-soft);
}

.data-table__loading {
  display: flex;
  flex-direction: column;
  gap: 1px;
  padding: 12px;
}

.data-table__skeleton {
  height: 40px;
  border-radius: var(--radius-sm);
  background: linear-gradient(
    90deg,
    var(--paper-sunken),
    var(--paper-raised),
    var(--paper-sunken)
  );
  background-size: 200% 100%;
  animation: table-shimmer 1.4s linear infinite;
}

.data-table__error {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-7);
  font-size: var(--text-sm);
  color: var(--ink-soft);
}

.data-table__retry {
  height: 34px;
  padding: 0 14px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
}

@keyframes table-shimmer {
  from { background-position: 200% 0; }
  to { background-position: -200% 0; }
}

@media (prefers-reduced-motion: reduce) {
  .data-table__skeleton {
    animation: none;
  }
}
</style>
