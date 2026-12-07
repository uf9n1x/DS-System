<template>
  <button
    v-if="mobileOpen"
    type="button"
    class="side-tree__scrim"
    aria-label="关闭分类"
    @click="$emit('close')"
  />
  <aside
    class="side-tree flex shrink-0 flex-col overflow-hidden border-r border-[var(--rule)]"
    :class="{ 'is-mobile-open': mobileOpen }"
    :style="{ width: collapsed ? '72px' : 'var(--sidebar-width)' }"
    aria-label="资料分类"
  >
    <div
      class="flex h-12 items-center gap-2 px-3"
      :class="collapsed ? 'justify-center' : 'justify-between'"
      data-test="rail-header"
    >
      <span
        v-if="!collapsed"
        class="font-mono text-[11px] font-medium uppercase tracking-[0.16em] text-[var(--ink-faint)]"
      >
        资料分类
      </span>
      <div class="flex items-center gap-1">
        <button
          v-if="!collapsed && isAdmin"
          type="button"
          class="rounded-[3px] px-2 py-1 text-xs font-medium text-[var(--accent)] transition-colors hover:bg-[var(--accent-soft)]"
          @click="$emit('create-root')"
        >
          + 新建
        </button>
        <button
          type="button"
          class="grid h-8 w-8 place-items-center rounded-[3px] text-[var(--ink-soft)] transition-colors hover:bg-[var(--accent-soft)] hover:text-[var(--accent)]"
          :aria-label="collapsed ? '展开侧栏' : '收起侧栏'"
          @click="collapsed = !collapsed"
        >
          <svg class="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
            <path
              stroke-linecap="round"
              stroke-linejoin="round"
              stroke-width="2"
              :d="collapsed ? 'M9 5l7 7-7 7' : 'M15 5l-7 7 7 7'"
            />
          </svg>
        </button>
      </div>
    </div>

    <div class="mx-3 h-px bg-[var(--rule)]" />

    <div class="min-h-0 flex-1 overflow-y-auto py-2" :class="collapsed ? 'px-1.5' : 'px-2'">
      <div v-if="treeStore.loading" class="space-y-2 p-2">
        <div v-for="index in 4" :key="index" class="h-9 animate-pulse rounded-[3px] bg-[var(--paper-sunken)]" />
      </div>
      <EmptyState v-else-if="!treeStore.tree.length" text="还没有任何分类" />
      <div v-else role="tree" aria-label="资料分类树">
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
import { useAuthStore } from '../store/auth'
import TreeNode from './TreeNode.vue'
import EmptyState from './EmptyState.vue'

// 侧边分类树容器
defineProps({
  activeId: { type: [String, Number], default: null },
  mobileOpen: { type: Boolean, default: false },
})
defineEmits(['open', 'request', 'create-root', 'close'])
const treeStore = useTreeStore()
const auth = useAuthStore()
const collapsed = ref(false)
const isAdmin = auth.user?.role === 'admin'
</script>

<style scoped>
.side-tree__scrim {
  display: none;
}

.side-tree {
  background: var(--paper);
  transition: width var(--dur-base) var(--ease-out);
}

@media (max-width: 1023px) {
  .side-tree {
    position: fixed;
    top: calc(var(--topbar-height) + 12px);
    bottom: 12px;
    left: 12px;
    z-index: 60;
    width: var(--sidebar-width) !important;
    max-width: 92vw;
    transform: translateX(calc(-100% - 16px));
    border: 1px solid var(--rule);
    border-radius: var(--radius-md);
    background: var(--paper-raised);
    box-shadow: var(--shadow-3);
    transition: transform var(--dur-base) var(--ease-out);
  }

  .side-tree.is-mobile-open {
    transform: none;
  }

  .side-tree__scrim {
    position: fixed;
    inset: 0;
    z-index: 55;
    display: block;
    border: 0;
    background: rgba(28, 25, 23, 0.32);
  }
}
</style>
