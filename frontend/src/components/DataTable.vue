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
              v-for="field in fields"
              :key="field.name"
              :class="{ 'is-number': isNumber(field) }"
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
            <th v-if="canEdit" class="data-table__actions-head" scope="col">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.id" class="row-hover">
            <td
              v-for="field in fields"
              :key="field.name"
              :data-field="field.name"
              :class="{ 'is-number': isNumber(field) }"
            >
              <button
                v-if="field.field_type === 'attachment'"
                type="button"
                class="data-table__attachment"
                :aria-label="`${field.display_name}附件`"
                @click="$emit('attachments', { row, field })"
              >
                {{ (row[field.name] || []).length }} 个
              </button>
              <template v-else-if="field.field_type === 'bool'">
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
            </td>
            <td v-if="canEdit" class="data-table__actions">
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
// 数据表：吸顶表头、数字右对齐、空值统一显示破折号
defineProps({
  fields: { type: Array, default: () => [] },
  rows: { type: Array, default: () => [] },
  canEdit: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  sortBy: { type: String, default: null },
  sortDir: { type: String, default: 'asc' },
})
defineEmits(['edit', 'remove', 'sort', 'retry', 'attachments'])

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
</script>

<style scoped>
.data-table {
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.72);
  overflow: hidden;
}

.data-table__scroll {
  max-height: calc(100vh - 320px);
  overflow: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--text-sm);
}

thead {
  position: sticky;
  top: 0;
  z-index: 2;
  background: rgba(242, 248, 255, 0.96);
  backdrop-filter: blur(10px);
}

th {
  padding: 10px 14px;
  border-bottom: 1px solid var(--line);
  text-align: left;
  font-size: var(--text-xs);
  font-weight: 500;
  color: var(--ink-soft);
  white-space: nowrap;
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
  height: 48px;
  padding: 0 14px;
  border-bottom: 1px solid var(--line);
  color: var(--ink);
  white-space: nowrap;
}

tbody tr:nth-child(even) {
  background: rgba(47, 124, 246, 0.02);
}

tbody tr:hover {
  background: rgba(47, 124, 246, 0.03);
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
  color: var(--accent);
  font-size: var(--text-xs);
}

.data-table__actions-head {
  text-align: right;
}

.data-table__actions {
  text-align: right;
}

.data-table__actions button {
  padding: 4px 6px;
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
  background: rgba(229, 72, 77, 0.08);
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
    rgba(255, 255, 255, 0.35),
    rgba(255, 255, 255, 0.8),
    rgba(255, 255, 255, 0.35)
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
