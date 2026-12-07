<template>
  <article
    class="content-card edge-light hover-lift"
    :class="`content-card--${item.node_type}`"
  >
    <button
      type="button"
      data-test="card-main"
      class="content-card__main"
      @click="$emit('open', item)"
    >
      <span class="content-card__icon" aria-hidden="true">
        <svg
          v-if="item.node_type === 'category'"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="1.6"
        >
          <path d="M3.5 7.5a2 2 0 0 1 2-2h3.6l1.8 2h7.6a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z" />
        </svg>
        <svg
          v-else-if="item.node_type === 'table'"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="1.6"
        >
          <rect x="3.5" y="4.5" width="17" height="15" rx="2" />
          <path d="M3.5 9.5h17M9 9.5v10M15 9.5v10" />
        </svg>
        <svg
          v-else-if="item.node_type === 'document' && item.file_kind === 'image'"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="1.6"
        >
          <rect x="3.5" y="4.5" width="17" height="15" rx="2" />
          <circle cx="9" cy="9.5" r="1.5" />
          <path d="m5.5 17 4.2-4.2 3.1 3.1 2.2-2.2 3.5 3.3" />
        </svg>
        <svg
          v-else
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="1.6"
        >
          <path d="M6.5 3.5h7l4 4v13h-11z" />
          <path d="M13.5 3.5v4h4M9 12h6M9 15.5h6" />
        </svg>
      </span>

      <span class="content-card__body">
        <span class="content-card__name">{{ item.name }}</span>
        <span class="content-card__meta">
          <span>{{ typeLabel }}</span>
          <span
            v-if="documentBadge"
            class="content-card__ext"
            data-test="card-extension"
          >{{ documentBadge }}</span>
          <span
            v-if="tableMetrics"
            class="content-card__metrics"
            data-test="card-metrics"
          >{{ tableMetrics }}</span>
          <span
            v-if="categoryCount"
            class="content-card__metrics"
            data-test="card-count"
          >{{ categoryCount }}</span>
          <span aria-hidden="true">·</span>
          <span>{{ updatedLabel }}</span>
        </span>
      </span>
    </button>

    <div class="content-card__side">
      <span class="content-card__badge">{{ permissionText }}</span>
      <button
        v-if="canManage && !item.restricted"
        type="button"
        data-test="card-remove"
        class="content-card__remove"
        aria-label="删除"
        @click="$emit('remove', item)"
      >
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
          <path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3" />
        </svg>
      </button>
    </div>
  </article>
</template>

<script setup>
import { computed } from 'vue'
import { permissionLabel } from '../utils/permission'

// 内容卡片：分类、资料表、文档共用结构，类型只通过色彩与图标区分
const props = defineProps({
  item: { type: Object, required: true },
  canManage: { type: Boolean, default: false },
})
defineEmits(['open', 'remove'])

const typeLabel = computed(() => ({
  category: '分类',
  table: '数据库表',
  document: '文档',
}[props.item.node_type] || '内容'))

// 文档扩展名徽章；旧数据缺少 extension 时不渲染空徽章
const documentBadge = computed(() => {
  if (props.item.node_type !== 'document' || !props.item.extension) return ''
  return String(props.item.extension).toUpperCase()
})

// 资料表规模：数字使用等宽字体，缺失字段时对应片段不展示
const tableMetrics = computed(() => {
  if (props.item.node_type !== 'table') return ''
  const parts = []
  if (Number.isFinite(props.item.field_count)) {
    parts.push(`${props.item.field_count} 字段`)
  }
  if (Number.isFinite(props.item.row_count)) {
    parts.push(`${props.item.row_count} 行`)
  }
  return parts.join(' · ')
})

// 分类下当前用户可见的直接子节点数
const categoryCount = computed(() => {
  if (props.item.node_type !== 'category') return ''
  return Number.isFinite(props.item.child_count)
    ? `${props.item.child_count} 项`
    : ''
})

const permissionText = computed(() => (
  props.item.restricted ? '受限' : permissionLabel(props.item.permission)
))

const updatedLabel = computed(() => {
  const value = props.item.updated_at || props.item.created_at
  return value ? value.slice(0, 10) : '—'
})
</script>

<style scoped>
.content-card {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  min-height: 76px;
  padding: 0 var(--space-4);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.78);
  transition:
    transform var(--dur-fast) var(--ease-out),
    box-shadow var(--dur-fast) var(--ease-out),
    background-color var(--dur-fast) ease;
}

.content-card:hover {
  transform: translateY(-2px);
  background: rgba(255, 255, 255, 0.94);
  box-shadow: var(--shadow-2);
}

.content-card__main {
  display: flex;
  flex: 1;
  align-items: center;
  gap: var(--space-3);
  min-width: 0;
  padding: var(--space-3) 0;
  text-align: left;
}

.content-card__icon {
  display: grid;
  flex-shrink: 0;
  width: 40px;
  height: 40px;
  place-items: center;
  border-radius: 11px;
}

.content-card__icon svg {
  width: 20px;
  height: 20px;
}

.content-card--category .content-card__icon {
  background: rgba(56, 214, 196, 0.14);
  color: #0f8f83;
}

.content-card--table .content-card__icon {
  background: rgba(47, 124, 246, 0.13);
  color: var(--accent);
}

.content-card--document .content-card__icon {
  background: rgba(91, 114, 144, 0.12);
  color: var(--ink-soft);
}

.content-card__body {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.content-card__name {
  overflow: hidden;
  font-size: var(--text-base);
  font-weight: 500;
  color: var(--ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.content-card__meta {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
  white-space: nowrap;
}

.content-card__ext {
  display: inline-flex;
  padding: 0 5px;
  border: 1px solid var(--line-strong, var(--line));
  border-radius: 4px;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.04em;
  line-height: 15px;
  color: var(--ink-soft);
  background: rgba(255, 255, 255, 0.72);
}

.content-card__metrics {
  color: var(--ink-soft);
  font-variant-numeric: tabular-nums;
}

.content-card__side {
  display: flex;
  flex-shrink: 0;
  align-items: center;
  gap: var(--space-2);
}

.content-card__badge {
  display: inline-flex;
  padding: 2px 8px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--ink-soft);
}

@media (max-width: 899px) {
  .content-card__badge {
    display: none;
  }
}

.content-card__remove {
  display: grid;
  width: 32px;
  height: 32px;
  place-items: center;
  border-radius: var(--radius-sm);
  color: var(--ink-faint);
  opacity: 0;
  transition:
    opacity var(--dur-fast) ease,
    color var(--dur-fast) ease,
    background-color var(--dur-fast) ease;
}

.content-card__remove svg {
  width: 16px;
  height: 16px;
}

.content-card:hover .content-card__remove,
.content-card__remove:focus-visible {
  opacity: 1;
}

.content-card__remove:hover {
  background: rgba(229, 72, 77, 0.08);
  color: var(--danger);
}
</style>
