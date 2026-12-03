<template>
  <aside class="w-72 shrink-0 border-r border-slate-200 bg-white overflow-y-auto">
    <div class="p-3 flex items-center justify-between border-b border-slate-100">
      <span class="text-sm font-semibold text-slate-700">资料分类</span>
      <button
        class="text-xs text-primary-600 hover:text-primary-800"
        @click="$emit('create-root')"
      >
        + 新建分类
      </button>
    </div>

    <div v-if="treeStore.loading" class="p-4 text-sm text-slate-400">加载中…</div>
    <EmptyState v-else-if="!treeStore.tree.length" text="还没有任何分类" />
    <div v-else class="p-2">
      <TreeNode
        v-for="node in treeStore.tree"
        :key="node.id"
        :node="node"
        :active-id="activeId"
        :expanded-ids="treeStore.expanded"
        @open="$emit('open', $event)"
        @toggle="treeStore.toggle"
        @request="$emit('request', $event)"
      />
    </div>
  </aside>
</template>

<script setup>
import { useTreeStore } from '../store/tree'
import TreeNode from './TreeNode.vue'
import EmptyState from './EmptyState.vue'

// 侧边分类树容器
defineProps({ activeId: { type: [String, Number], default: null } })
defineEmits(['open', 'request', 'create-root'])
const treeStore = useTreeStore()
</script>
