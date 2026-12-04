<template>
  <aside
    class="glass-panel flex shrink-0 flex-col overflow-hidden transition-[width] duration-300"
    :style="{ width: collapsed ? '72px' : 'var(--sidebar-width)' }"
    aria-label="资料分类"
  >
    <div class="flex h-12 items-center justify-between gap-2 px-3">
      <span
        v-if="!collapsed"
        class="font-display text-[13px] font-semibold tracking-[0.08em] text-[var(--ink-soft)]"
      >
        资料分类
      </span>
      <div class="flex items-center gap-1">
        <button
          v-if="!collapsed"
          type="button"
          class="rounded-md px-2 py-1 text-xs font-medium text-[var(--accent)] transition-colors hover:bg-[var(--accent-soft)]"
          @click="$emit('create-root')"
        >
          + 新建
        </button>
        <button
          type="button"
          class="grid h-8 w-8 place-items-center rounded-md text-[var(--ink-soft)] transition-colors hover:bg-white/70 hover:text-[var(--accent)]"
          :aria-label="collapsed ? '展开侧栏' : '收起侧栏'"
          @click="collapsed = !collapsed"
        >
          <svg class="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h10M4 18h16" />
          </svg>
        </button>
      </div>
    </div>

    <div class="glass-divider mx-3" />

    <div class="min-h-0 flex-1 overflow-y-auto px-2 py-2">
      <div v-if="treeStore.loading" class="space-y-2 p-2">
        <div v-for="index in 4" :key="index" class="h-9 animate-pulse rounded-lg bg-white/60" />
      </div>
      <EmptyState v-else-if="!treeStore.tree.length" text="还没有任何分类" />
      <div v-else>
        <TreeNode
          v-for="node in treeStore.tree"
          :key="node.id"
          :node="node"
          :active-id="activeId"
          :expanded-ids="treeStore.expanded"
          :collapsed="collapsed"
          @open="$emit('open', $event)"
          @toggle="treeStore.toggle"
          @request="$emit('request', $event)"
        />
      </div>
    </div>
  </aside>
</template>

<script setup>
import { ref } from 'vue'
import { useTreeStore } from '../store/tree'
import TreeNode from './TreeNode.vue'
import EmptyState from './EmptyState.vue'

// 侧边分类树容器
defineProps({ activeId: { type: [String, Number], default: null } })
defineEmits(['open', 'request', 'create-root'])
const treeStore = useTreeStore()
const collapsed = ref(false)
</script>
