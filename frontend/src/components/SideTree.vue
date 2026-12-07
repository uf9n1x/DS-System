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

    <div v-if="!collapsed" class="side-tree__filter">
      <input
        ref="filterInput"
        v-model="filterKeyword"
        data-test="tree-filter"
        class="side-tree__filter-input"
        type="search"
        placeholder="筛选名称或类型"
        aria-label="筛选分类"
        @keydown.esc.prevent="clearFilter(true)"
      />
      <button
        v-if="filterKeyword"
        type="button"
        class="side-tree__filter-clear"
        aria-label="清除筛选"
        @click="clearFilter(true)"
      >
        ×
      </button>
    </div>

    <div class="min-h-0 flex-1 overflow-y-auto py-2" :class="collapsed ? 'px-1.5' : 'px-2'">
      <div v-if="treeStore.loading" class="space-y-2 p-2">
        <div v-for="index in 4" :key="index" class="h-9 animate-pulse rounded-[3px] bg-[var(--paper-sunken)]" />
      </div>
      <EmptyState v-else-if="!treeStore.tree.length" text="还没有任何分类" />
      <div v-else-if="filterActive && !filteredTree.length" class="side-tree__no-match">
        <p>没有匹配的内容</p>
        <button type="button" @click="clearFilter(true)">清除筛选</button>
      </div>
      <div
        v-else
        ref="treeRoot"
        role="tree"
        aria-label="资料分类树"
        @keydown="onTreeKeydown"
      >
        <TreeNode
          v-for="node in filteredTree"
          :key="node.id"
          :node="node"
          :active-id="activeId"
          :expanded-ids="displayExpanded"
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
import { computed, nextTick, ref } from 'vue'
import { useTreeStore } from '../store/tree'
import { useAuthStore } from '../store/auth'
import TreeNode from './TreeNode.vue'
import EmptyState from './EmptyState.vue'
import { nodeTypeMeta } from '../utils/nodeType'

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
const filterKeyword = ref('')
const filterInput = ref(null)
const treeRoot = ref(null)

const filterActive = computed(() => Boolean(filterKeyword.value.trim()))

/**
 * 判断节点是否命中当前筛选词。
 *
 * 命中规则：名称包含关键词，或类型徽章/类型名称/扩展名包含关键词。
 *
 * @param {object} node 树节点
 * @returns {boolean} 是否命中
 */
function matchNode(node) {
  const query = filterKeyword.value.trim().toLowerCase()
  if (!query) return true
  const meta = nodeTypeMeta(node)
  const extension = String(node.extension || '').toLowerCase()
  return [
    node.name,
    meta.label,
    meta.badge,
    meta.key,
    extension,
  ].some((value) => String(value || '').toLowerCase().includes(query))
}

/**
 * 递归过滤树：保留命中节点及其祖先链，未命中的兄弟节点隐藏。
 *
 * @param {Array} nodes 节点列表
 * @returns {Array} 过滤后的树
 */
function filterNodes(nodes) {
  const result = []
  for (const node of nodes || []) {
    const children = filterNodes(node.children)
    if (matchNode(node) || children.length) {
      result.push({ ...node, children })
    }
  }
  return result
}

const filteredTree = computed(() => (
  filterActive.value ? filterNodes(treeStore.tree) : treeStore.tree
))

// 筛选时展开全部含子节点的命中分支，保证结果直接可见
const displayExpanded = computed(() => {
  if (!filterActive.value) return treeStore.expanded
  const ids = []
  const walk = (nodes) => {
    for (const node of nodes) {
      if (node.children?.length) {
        ids.push(node.id)
        walk(node.children)
      }
    }
  }
  walk(filteredTree.value)
  return Array.from(new Set([...treeStore.expanded, ...ids]))
})

// 清空筛选；可选把焦点还给筛选框
function clearFilter(focus = false) {
  filterKeyword.value = ''
  if (!focus) return
  nextTick(() => filterInput.value?.focus())
}

// 当前树中所有可见行
function treeRows() {
  return Array.from(treeRoot.value?.querySelectorAll('[role="treeitem"]') || [])
}

// 聚焦某一行并保证其滚动到可视区域
function focusRow(row) {
  if (!row) return
  row.focus()
  row.scrollIntoView({ block: 'nearest' })
}

/**
 * 树键盘导航：上下移动、左右展开/收起或进出子级、Home/End 跳首尾。
 *
 * @param {KeyboardEvent} event 键盘事件
 * @returns {void}
 */
function onTreeKeydown(event) {
  const row = event.target.closest?.('[role="treeitem"]')
  if (!row || !treeRoot.value?.contains(row)) return
  const rows = treeRows()
  const index = rows.indexOf(row)
  if (index < 0) return
  const level = Number(row.getAttribute('aria-level') || 1)
  const expanded = row.getAttribute('aria-expanded')

  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault()
    focusRow(rows[index + (event.key === 'ArrowDown' ? 1 : -1)])
    return
  }
  if (event.key === 'Home' || event.key === 'End') {
    event.preventDefault()
    focusRow(event.key === 'Home' ? rows[0] : rows[rows.length - 1])
    return
  }
  if (event.key === 'ArrowRight') {
    if (expanded === 'true') {
      const next = rows[index + 1]
      if (next && Number(next.getAttribute('aria-level') || 1) > level) {
        event.preventDefault()
        focusRow(next)
      }
      return
    }
    const toggle = row.querySelector('button[aria-label="展开子分类"]')
    if (toggle) {
      event.preventDefault()
      toggle.click()
    }
    return
  }
  if (event.key === 'ArrowLeft') {
    if (expanded === 'true') {
      event.preventDefault()
      row.querySelector('button[aria-label="收起子分类"]')?.click()
      return
    }
    for (let cursor = index - 1; cursor >= 0; cursor -= 1) {
      if (Number(rows[cursor].getAttribute('aria-level') || 1) < level) {
        event.preventDefault()
        focusRow(rows[cursor])
        return
      }
    }
  }
}
</script>

<style scoped>
.side-tree__scrim {
  display: none;
}

.side-tree {
  background: var(--paper);
  transition: width var(--dur-base) var(--ease-out);
}

.side-tree__filter {
  position: relative;
  padding: 10px 12px 2px;
}

.side-tree__filter-input {
  width: 100%;
  height: 32px;
  padding: 0 26px 0 10px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  font-size: var(--text-xs);
  color: var(--ink);
  outline: none;
}

.side-tree__filter-input::placeholder {
  color: var(--ink-faint);
}

.side-tree__filter-input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}

.side-tree__filter-clear {
  position: absolute;
  top: 14px;
  right: 18px;
  display: grid;
  width: 20px;
  height: 20px;
  place-items: center;
  border-radius: var(--radius-xs);
  color: var(--ink-faint);
}

.side-tree__filter-clear:hover {
  background: var(--paper-sunken);
  color: var(--ink);
}

.side-tree__no-match {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 24px 12px;
  font-size: var(--text-xs);
  color: var(--ink-faint);
  text-align: center;
}

.side-tree__no-match button {
  padding: 4px 8px;
  border-radius: var(--radius-xs);
  color: var(--accent);
}

.side-tree__no-match button:hover {
  background: var(--accent-soft);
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
