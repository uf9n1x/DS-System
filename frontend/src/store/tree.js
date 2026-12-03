import { defineStore } from 'pinia'
import { nodesApi } from '../api/nodes'

// 分类树状态：一次拉取整棵可见树，展开状态存本地
export const useTreeStore = defineStore('tree', {
  state: () => ({
    tree: [],
    loading: false,
    expanded: JSON.parse(localStorage.getItem('treeExpanded') || '[]'),
  }),
  actions: {
    // 加载当前用户可见树
    async load() {
      this.loading = true
      try {
        const response = await nodesApi.tree()
        this.tree = response.data.tree
      } finally {
        this.loading = false
      }
    },
    // 切换展开状态并持久化
    toggle(nodeId) {
      const index = this.expanded.indexOf(nodeId)
      if (index >= 0) {
        this.expanded.splice(index, 1)
      } else {
        this.expanded.push(nodeId)
      }
      localStorage.setItem('treeExpanded', JSON.stringify(this.expanded))
    },
    // 重新加载树
    async refresh() {
      await this.load()
    },
  },
})
