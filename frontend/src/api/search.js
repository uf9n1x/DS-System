import client from './client'

export const searchApi = {
  // 全局搜索
  query: (keyword, limit = 20) =>
    client.get('/search', { params: { q: keyword, limit } }),
}
