import client from './client'

export const adminApi = {
  // 用户列表
  users: () => client.get('/admin/users'),
  // 创建用户
  createUser: (payload) => client.post('/admin/users', payload),
  // 审核/停用/重置密码
  updateUser: (id, payload) => client.put(`/admin/users/${id}`, payload),
  // 组列表
  groups: () => client.get('/admin/groups'),
  // 创建组
  createGroup: (payload) => client.post('/admin/groups', payload),
  // 改组或成员
  updateGroup: (id, payload) => client.put(`/admin/groups/${id}`, payload),
  // 删除组
  removeGroup: (id) => client.delete(`/admin/groups/${id}`),
  // 审计日志
  auditLogs: (params) => client.get('/admin/audit-logs', { params }),
  // 待审申请
  pendingRequests: (params) =>
    client.get('/admin/access-requests', { params }),
  // 我的申请
  myRequests: () => client.get('/access-requests/mine'),
  // 审批
  reviewRequest: (id, payload) =>
    client.post(`/admin/access-requests/${id}/review`, payload),
  // 回收站
  recycleBin: (params) => client.get('/recycle-bin', { params }),
  // 恢复
  restore: (batchId) => client.post(`/recycle-bin/${batchId}/restore`),
  // 彻底删除
  purge: (batchId, confirmName) =>
    client.delete(`/recycle-bin/${batchId}`, {
      data: { confirm_name: confirmName },
    }),
  // 立即备份
  backup: () => client.post('/admin/backup'),
}
