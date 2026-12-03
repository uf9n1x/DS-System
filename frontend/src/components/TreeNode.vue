<template>
  <div>
    <div
      class="group flex items-center gap-1 rounded-md px-2 py-1.5 cursor-pointer hover:bg-slate-100"
      :class="{ 'bg-primary-50 text-primary-700': active }"
      :style="{ paddingLeft: `${depth * 12 + 8}px` }"
      @click="onClick"
    >
      <button
        v-if="node.node_type === 'category' && node.children?.length"
        class="w-4 h-4 text-slate-400"
        @click.stop="$emit('toggle', node.id)"
      >
        <svg v-if="expanded" class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" />
        </svg>
        <svg v-else class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
        </svg>
      </button>
      <span v-else class="w-4"></span>

      <span class="text-sm" :class="node.restricted ? 'text-slate-400' : ''">
        {{ node.name }}
      </span>
      <PermissionBadge
        v-if="node.permission || node.restricted"
        :permission="node.permission"
        :restricted="node.restricted"
      />
    </div>

    <div v-if="expanded && node.children?.length">
      <TreeNode
        v-for="child in node.children"
        :key="child.id"
        :node="child"
        :depth="depth + 1"
        :active-id="activeId"
        :expanded-ids="expandedIds"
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
