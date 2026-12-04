<template>
  <div>
    <div
      class="edge-light group flex h-10 cursor-pointer items-center rounded-lg transition-colors"
      :class="active
        ? 'is-active bg-[var(--accent-soft)] text-[var(--accent-strong)]'
        : 'text-[var(--ink)] hover:bg-white/70',
        collapsed ? 'justify-center gap-0 px-0' : 'gap-1 px-2'"
      :style="collapsed ? undefined : { paddingLeft: `${depth * 12 + 8}px` }"
      :title="collapsed ? node.name : undefined"
      @click="onClick"
    >
      <button
        v-if="!collapsed && node.node_type === 'category' && node.children?.length"
        class="h-4 w-4 shrink-0 text-[var(--ink-faint)]"
        :aria-label="expanded ? '收起子分类' : '展开子分类'"
        @click.stop="$emit('toggle', node.id)"
      >
        <svg v-if="expanded" class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" />
        </svg>
        <svg v-else class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
        </svg>
      </button>
      <span v-else class="w-4 shrink-0"></span>

      <span
        v-if="collapsed"
        class="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-white/70 text-[var(--ink-soft)]"
        aria-hidden="true"
      >
        <svg
          v-if="node.node_type === 'category'"
          class="h-3.5 w-3.5"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7"
            d="M3.5 7.5a2 2 0 012-2h3.6l1.8 2h7.6a2 2 0 012 2v8a2 2 0 01-2 2h-13a2 2 0 01-2-2z" />
        </svg>
        <svg
          v-else-if="node.node_type === 'table'"
          class="h-3.5 w-3.5"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <rect x="3.5" y="4.5" width="17" height="15" rx="2" stroke-width="1.7" />
          <path stroke-linecap="round" stroke-width="1.7" d="M3.5 9.5h17M9 9.5v10M15 9.5v10" />
        </svg>
        <svg
          v-else
          class="h-3.5 w-3.5"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7"
            d="M6.5 3.5h7l4 4v13h-11zM13.5 3.5v4h4M9 12h6M9 15.5h6" />
        </svg>
      </span>

      <span
        v-if="!collapsed"
        class="flex-1 truncate text-sm"
        :class="node.restricted ? 'text-[var(--ink-faint)]' : ''"
      >
        {{ node.name }}
      </span>
      <PermissionBadge
        v-if="!collapsed && (node.permission || node.restricted)"
        :permission="node.permission"
        :restricted="node.restricted"
      />
    </div>

    <div v-if="expanded && node.children?.length && !collapsed">
      <TreeNode
        v-for="child in node.children"
        :key="child.id"
        :node="child"
        :depth="depth + 1"
        :active-id="activeId"
        :expanded-ids="expandedIds"
        :collapsed="collapsed"
        @open="$emit('open', $event)"
        @toggle="$emit('toggle', $event)"
        @request="$emit('request', $event)"
      />
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import PermissionBadge from './PermissionBadge.vue'

// 递归树节点：受限节点只显示名称与申请入口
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

// 点击节点：受限节点弹申请，其余打开内容
function onClick() {
  if (props.node.restricted) {
    emit('request', props.node)
    return
  }
  emit('open', props.node)
}
</script>
