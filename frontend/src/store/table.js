import { defineStore } from 'pinia'
import { tablesApi } from '../api/tables'

// 单表状态：元数据、行、分页与筛选条件
export const useTableStore = defineStore('table', {
  state: () => ({
    meta: null,
    rows: [],
    total: 0,
    page: 1,
    pageSize: 50,
    filters: {},
    sortBy: null,
    sortDir: 'asc',
    loading: false,
  }),
  actions: {
    // 切换资料表时清空上一张表的残留状态，避免串表
    reset() {
      this.meta = null
      this.rows = []
      this.total = 0
      this.page = 1
      this.filters = {}
      this.sortBy = null
      this.sortDir = 'asc'
    },
    // 加载元数据
    async loadMeta(tableId) {
      const response = await tablesApi.get(tableId)
      this.meta = response.data.table
    },
    // 加载当前页数据
    async loadRows(tableId) {
      this.loading = true
      try {
        const response = await tablesApi.rows(tableId, {
          page: this.page,
          page_size: this.pageSize,
          sort_by: this.sortBy || undefined,
          sort_dir: this.sortDir,
          ...this.filters,
        })
        this.rows = response.data.rows
        this.total = response.data.total
      } finally {
        this.loading = false
      }
    },
    // 切换页码
    async goPage(tableId, page) {
      this.page = page
      await this.loadRows(tableId)
    },
    // 更新筛选并回到第一页
    async applyFilters(tableId, filters) {
      this.filters = filters
      this.page = 1
      await this.loadRows(tableId)
    },
    // 调整每页条数并回到第一页
    async setPageSize(tableId, pageSize) {
      this.pageSize = pageSize
      this.page = 1
      await this.loadRows(tableId)
    },
  },
})
