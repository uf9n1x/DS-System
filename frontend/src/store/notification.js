import { defineStore } from 'pinia'
import client from '../api/client'

// 通知状态：列表、未读数与分页
export const useNotificationStore = defineStore('notification', {
  state: () => ({
    items: [],
    unread: 0,
    total: 0,
    page: 1,
    pageSize: 20,
  }),
  actions: {
    // 加载通知列表
    async load(unreadOnly = false) {
      const response = await client.get('/notifications', {
        params: {
          page: this.page,
          page_size: this.pageSize,
          unread: unreadOnly ? 'true' : 'false',
        },
      })
      this.items = response.data.notifications
      this.unread = response.data.unread
      this.total = response.data.total
    },
    // 标记单条已读
    async markRead(id) {
      await client.post(`/notifications/${id}/read`)
      await this.load()
    },
    // 全部已读
    async markAllRead() {
      await client.post('/notifications/read-all')
      await this.load()
    },
    // 切换页码并重新加载
    async goPage(page, unreadOnly = false) {
      this.page = page
      await this.load(unreadOnly)
    },
  },
})
