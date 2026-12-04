import client from './client'

export const nodesApi = {
  // 获取当前用户可见树
  tree: () => client.get('/nodes/tree'),
  // 获取节点详情
  detail: (id) => client.get(`/nodes/${id}`),
  // 获取直接子节点
  children: (id) => client.get(`/nodes/${id}/children`),
  // 新建分类
  create: (payload) => client.post('/nodes', payload),
  // 重命名 / 移动 / 排序 / 保密
  update: (id, payload) => client.put(`/nodes/${id}`, payload),
  // 软删除
  remove: (id) => client.delete(`/nodes/${id}`),
  // 直接授权列表
  acl: (id) => client.get(`/nodes/${id}/acl`),
  // 新增或更新授权
  grantAcl: (id, payload) => client.post(`/nodes/${id}/acl`, payload),
  // 撤销授权
  revokeAcl: (id, params) => client.delete(`/nodes/${id}/acl`, { params }),
  // 权限解释
  explain: (id) => client.get(`/nodes/${id}/acl/explain`),
  // 授权面板
  aclPanel: (id) => client.get(`/nodes/${id}/acl/panel`),
  // 可授权主体（manage 校验）
  aclPrincipals: (id, params) => client.get(`/nodes/${id}/acl/principals`, { params }),
  // 受限节点
  restricted: () => client.get('/nodes/restricted'),
  // 申请访问
  requestAccess: (id, reason) =>
    client.post(`/nodes/${id}/access-requests`, { reason }),
}
