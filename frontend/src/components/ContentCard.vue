<template>
  <article class="content-card index-entry edge-light" :style="{ '--type-tone': meta.tone }">
    <button
      type="button"
      data-test="card-main"
      class="index-entry__main"
      @click="$emit('open', item)"
    >
      <span class="index-entry__icon" aria-hidden="true">
        <NodeTypeIcon :icon="meta.icon" :size="18" />
      </span>

      <span class="index-entry__body">
        <span class="index-entry__top">
          <span class="content-card__name index-entry__name" :title="item.name">{{ item.name }}</span>
          <span v-if="meta.badge" class="index-entry__type" data-test="card-type-badge">
            {{ meta.badge }}
          </span>
        </span>
        <span class="index-entry__meta">
          <span>{{ typeLabel }}</span>
          <span
            v-if="documentBadge"
            class="index-entry__ext"
            data-test="card-extension"
          >{{ documentBadge }}</span>
          <span
            v-if="tableMetrics"
            class="index-entry__metrics"
            data-test="card-metrics"
          >{{ tableMetrics }}</span>
          <span
            v-if="categoryCount"
            class="index-entry__metrics"
            data-test="card-count"
          >{{ categoryCount }}</span>
          <span aria-hidden="true">·</span>
          <span>{{ updatedLabel }}</span>
        </span>
      </span>
    </button>

    <div class="index-entry__side">
      <PermissionBadge :permission="item.permission" :restricted="item.restricted" />
      <button
        v-if="canManage && !item.restricted"
        type="button"
        data-test="card-remove"
        class="index-entry__remove"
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
import NodeTypeIcon from './NodeTypeIcon.vue'
import PermissionBadge from './PermissionBadge.vue'
import { nodeTypeMeta } from '../utils/nodeType'

// 索引条目：2px 类型竖条 + 1px 边框 + paper-raised 底，无阴影
const props = defineProps({
  item: { type: Object, required: true },
  canManage: { type: Boolean, default: false },
})
defineEmits(['open', 'remove'])

const meta = computed(() => nodeTypeMeta(props.item))

// 沿用旧文案，避免现有 E2E 断言失效
const typeLabel = computed(() => ({
  category: '分类',
  table: '数据库表',
  document: '文档',
}[props.item.node_type] || '内容'))

// 文档扩展名：旧数据缺少 extension 时不渲染空徽章
const documentBadge = computed(() => {
  if (props.item.node_type !== 'document' || !props.item.extension) return ''
  return String(props.item.extension).toUpperCase()
})

// 资料表规模：数字使用等宽字体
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

const updatedLabel = computed(() => {
  const value = props.item.updated_at || props.item.created_at
  return value ? value.slice(0, 10) : '—'
})
</script>

<style scoped>
.index-entry {
  display: flex;
  align-items: stretch;
  min-height: 64px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  transition:
    border-color var(--dur-fast) ease,
    background-color var(--dur-fast) ease;
}

.index-entry:hover {
  border-color: var(--rule-strong);
  background: var(--paper-raised);
}

.index-entry__main {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 12px;
  min-width: 0;
  padding: 12px 14px 12px 16px;
  text-align: left;
}

.index-entry__icon {
  display: grid;
  width: 22px;
  height: 22px;
  flex: none;
  place-items: center;
  color: var(--type-tone, var(--ink-soft));
}

.index-entry__body {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.index-entry__top {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.index-entry__name {
  overflow: hidden;
  font-size: var(--text-base);
  font-weight: 500;
  color: var(--ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.index-entry__type {
  display: inline-flex;
  height: 16px;
  flex: none;
  align-items: center;
  justify-content: center;
  padding: 0 5px;
  border: 1px solid var(--rule-strong);
  border-radius: var(--radius-xs);
  font-family: var(--font-mono);
  font-size: 9px;
  font-weight: 500;
  letter-spacing: 0.04em;
  line-height: 1;
  color: var(--ink-soft);
}

.index-entry__meta {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
  color: var(--ink-faint);
  white-space: nowrap;
}

.index-entry__ext {
  display: inline-flex;
  padding: 0 4px;
  border: 1px solid var(--rule);
  border-radius: 2px;
  font-size: 9px;
  font-weight: 500;
  letter-spacing: 0.04em;
  line-height: 14px;
  color: var(--ink-soft);
}

.index-entry__metrics {
  color: var(--ink-soft);
  font-variant-numeric: tabular-nums;
}

.index-entry__side {
  display: flex;
  flex-shrink: 0;
  align-items: center;
  gap: 8px;
  padding: 0 12px 0 4px;
}

.index-entry__remove {
  display: grid;
  width: 32px;
  height: 32px;
  place-items: center;
  border-radius: var(--radius-xs);
  color: var(--ink-faint);
  opacity: 0;
  transition:
    opacity var(--dur-fast) ease,
    color var(--dur-fast) ease,
    background-color var(--dur-fast) ease;
}

.index-entry__remove svg {
  width: 15px;
  height: 15px;
}

.index-entry:hover .index-entry__remove,
.index-entry__remove:focus-visible {
  opacity: 1;
}

.index-entry__remove:hover {
  background: rgba(163, 43, 43, 0.08);
  color: var(--danger);
}

@media (max-width: 899px) {
  .index-entry__side :deep(.badge) {
    display: none;
  }
}
</style>
