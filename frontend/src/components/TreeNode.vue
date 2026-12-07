<template>
  <div class="tree-node">
    <div
      class="tree-node__row edge-light group"
      :class="[
        active ? 'is-active' : '',
        collapsed ? 'is-collapsed' : '',
      ]"
      :style="rowStyle"
      role="treeitem"
      :aria-level="depth + 1"
      :aria-selected="active"
      :aria-expanded="hasChildren ? expanded : undefined"
      :aria-label="rowTitle"
      :title="rowTitle"
      tabindex="0"
      @click="onClick"
      @keydown.enter.prevent="onClick"
      @keydown.space.prevent="onClick"
      @mouseenter="onRowEnter"
      @mouseleave="onRowLeave"
      @focusin="focused = true"
      @focusout="focused = false"
    >
      <span
        v-for="guide in guides"
        :key="guide"
        class="tree-node__guide"
        :style="{ left: `${guide}px` }"
        aria-hidden="true"
      />
      <span
        v-if="depth > 0"
        class="tree-node__elbow"
        :style="{ left: `${guides[guides.length - 1]}px` }"
        aria-hidden="true"
      />

      <button
        v-if="!collapsed && hasChildren"
        type="button"
        class="tree-node__toggle"
        :aria-label="expanded ? '收起子分类' : '展开子分类'"
        @click.stop="$emit('toggle', node.id)"
      >
        <svg v-if="expanded" viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" />
        </svg>
        <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
        </svg>
      </button>
      <span v-else-if="!collapsed" class="tree-node__toggle-space" aria-hidden="true" />

      <span
        class="tree-node__icon"
        :class="{ 'tree-node__icon--rail': collapsed }"
        :style="{ color: meta.tone }"
        aria-hidden="true"
      >
        <NodeTypeIcon :icon="meta.icon" :size="collapsed ? 18 : 16" />
      </span>

      <span
        v-if="!collapsed"
        class="tree-node__name"
        :class="node.restricted ? 'is-restricted' : ''"
        :title="node.name"
      >
        {{ node.name }}
      </span>

      <span
        v-if="!collapsed && meta.badge"
        class="tree-node__badge"
        data-test="tree-type-badge"
      >
        {{ meta.badge }}
      </span>

      <span v-if="!collapsed" class="tree-node__permission">
        <PermissionBadge
          v-if="permissionVisible"
          :permission="node.permission"
          :restricted="node.restricted"
        />
      </span>
    </div>

    <div v-if="hasChildren && (expanded || collapsed)" class="tree-node__children">
      <TreeNode
        v-for="child in node.children"
        :key="child.id"
        :node="child"
        :depth="collapsed ? 0 : depth + 1"
        :active-id="activeId"
        :expanded-ids="expandedIds"
        :collapsed="collapsed"
        @open="$emit('open', $event)"
        @toggle="$emit('toggle', $event)"
        @request="$emit('request', $event)"
      />
    </div>
  </div>

  <Teleport to="body">
    <div
      v-if="tip.visible"
      class="side-tree__tip"
      role="tooltip"
      :style="{ left: `${tip.x}px`, top: `${tip.y}px` }"
    >
      {{ rowTitle }}
    </div>
  </Teleport>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import PermissionBadge from './PermissionBadge.vue'
import NodeTypeIcon from './NodeTypeIcon.vue'
import { nodeTypeMeta } from '../utils/nodeType'

// 递归树节点：类型图标 + 文本徽章 + 权限降噪 + 层级引导线
const props = defineProps({
  node: { type: Object, required: true },
  depth: { type: Number, default: 0 },
  activeId: { type: [String, Number], default: null },
  expandedIds: { type: Array, default: () => [] },
  collapsed: { type: Boolean, default: false },
})
const emit = defineEmits(['open', 'toggle', 'request'])

const expanded = computed(() => props.expandedIds.includes(props.node.id))
const active = computed(() => String(props.activeId) === String(props.node.id))
const hasChildren = computed(() => Boolean(props.node.children?.length))
const meta = computed(() => nodeTypeMeta(props.node))
const hovered = ref(false)
const focused = ref(false)
const tip = reactive({ visible: false, x: 0, y: 0 })

// 折叠态 tooltip 文案：名称 · 类型
const rowTitle = computed(() => `${props.node.name} · ${meta.value.label}`)

// 层级缩进：深度 ≥ 4 时步长从 12px 降到 8px
const step = computed(() => (props.depth >= 4 ? 8 : 12))
const guides = computed(() => (
  Array.from({ length: props.depth }, (_, index) => 12 + index * step.value)
))

// 行内边距与类型辅助色：激活时左竖条改为朱砂
const rowStyle = computed(() => ({
  '--type-tone': active.value ? 'var(--accent)' : meta.value.tone,
  ...(props.collapsed ? {} : { paddingLeft: `${props.depth * step.value + 8}px` }),
}))

// manage 默认隐藏；view/edit/受限常驻；hover、聚焦或激活时显示 manage
const permissionVisible = computed(() => (
  props.node.restricted
  || ['view', 'edit'].includes(props.node.permission)
  || (props.node.permission === 'manage' && (active.value || hovered.value || focused.value))
))

// 点击节点：受限节点弹申请，其余打开内容
function onClick() {
  if (props.node.restricted) {
    emit('request', props.node)
    return
  }
  emit('open', props.node)
}

// 悬停：展开态显示 manage 徽章；折叠态额外显示类型 tooltip
function onRowEnter(event) {
  hovered.value = true
  if (!props.collapsed) return
  const rect = event.currentTarget.getBoundingClientRect()
  tip.x = rect.right + 10
  tip.y = rect.top + rect.height / 2
  tip.visible = true
}

// 移出：同时清理徽章与 tooltip 状态
function onRowLeave() {
  hovered.value = false
  tip.visible = false
}
</script>

<style scoped>
.tree-node__row {
  position: relative;
  display: flex;
  min-height: 40px;
  align-items: center;
  gap: 6px;
  padding-right: 8px;
  border-radius: var(--radius-xs);
  color: var(--ink);
  cursor: pointer;
  transition:
    background-color var(--dur-fast) ease,
    color var(--dur-fast) ease;
}

.tree-node__row:hover {
  background: var(--paper-sunken);
}

.tree-node__row.is-active {
  background: var(--accent-soft);
  color: var(--accent-strong);
}

.tree-node__row.is-collapsed {
  justify-content: center;
  gap: 0;
  padding-right: 0;
  padding-left: 0 !important;
  border-radius: var(--radius-sm);
}

.tree-node__guide {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 1px;
  background: var(--rule);
  pointer-events: none;
}

.tree-node__row:hover .tree-node__guide,
.tree-node__row:focus-visible .tree-node__guide {
  background: var(--rule-strong);
}

.tree-node__elbow {
  position: absolute;
  top: 50%;
  width: 6px;
  height: 1px;
  background: var(--rule-strong);
  pointer-events: none;
}

.tree-node__toggle,
.tree-node__toggle-space {
  display: grid;
  width: 16px;
  height: 16px;
  flex: none;
  place-items: center;
  color: var(--ink-faint);
}

.tree-node__toggle:hover {
  color: var(--accent);
}

.tree-node__toggle svg {
  width: 14px;
  height: 14px;
}

.tree-node__icon {
  display: grid;
  width: 18px;
  height: 18px;
  flex: none;
  place-items: center;
}

.tree-node__icon--rail {
  width: 32px;
  height: 32px;
  border-radius: var(--radius-xs);
  background: var(--paper-raised);
}

.tree-node__row:hover .tree-node__icon--rail {
  background: var(--accent-soft);
}

.tree-node__name {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  font-size: var(--text-sm);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tree-node__name.is-restricted {
  color: var(--ink-faint);
}

.tree-node__badge {
  display: inline-flex;
  width: 34px;
  height: 16px;
  flex: none;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--rule-strong);
  border-radius: var(--radius-xs);
  background: var(--paper-raised);
  font-family: var(--font-mono);
  font-size: 9px;
  font-weight: 500;
  letter-spacing: 0.04em;
  line-height: 1;
  color: var(--ink-soft);
}

.tree-node__permission {
  display: inline-flex;
  width: 44px;
  flex: none;
  justify-content: flex-end;
}

.side-tree__tip {
  position: fixed;
  z-index: 200;
  padding: 5px 9px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-xs);
  background: var(--paper-raised);
  color: var(--ink);
  font-size: 12px;
  line-height: 1.4;
  white-space: nowrap;
  pointer-events: none;
  transform: translateY(-50%);
  box-shadow: var(--shadow-2);
}

@media (max-width: 1023px) {
  .tree-node__row {
    min-height: 44px;
  }
}
</style>
