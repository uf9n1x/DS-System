import client, { fetchBlob, fetchBlobWithMeta } from './client'

export const tablesApi = {
  // 字段设计器建表
  create: (payload) => client.post('/tables', payload),
  // 表元数据
  get: (id) => client.get(`/tables/${id}`),
  // 改结构
  update: (id, payload) => client.put(`/tables/${id}`, payload),
  // 软删除
  remove: (id) => client.delete(`/tables/${id}`),
  // 行列表
  rows: (id, params) => client.get(`/tables/${id}/rows`, { params }),
  // 新增行
  createRow: (id, values) => client.post(`/tables/${id}/rows`, { values }),
  // 更新行
  updateRow: (id, rowId, payload) =>
    client.put(`/tables/${id}/rows/${rowId}`, payload),
  // 删除行
  deleteRow: (id, rowId) => client.delete(`/tables/${id}/rows/${rowId}`),
  // 批量删除行
  batchDeleteRows: (id, ids) =>
    client.post(`/tables/${id}/rows/batch-delete`, { ids }),
  // 导入预览
  importPreview: (file) => {
    const form = new FormData()
    form.append('file', file)
    return client.post('/tables/import?mode=preview', form)
  },
  // 导入建表
  importNew: (file, parentId, displayName) => {
    const form = new FormData()
    form.append('file', file)
    form.append('parent_id', parentId)
    form.append('display_name', displayName)
    return client.post('/tables/import', form)
  },
  // 向已有表导入
  importRows: (id, file, allowDuplicates = false) => {
    const form = new FormData()
    form.append('file', file)
    form.append('allow_duplicates', String(allowDuplicates))
    return client.post(`/tables/${id}/rows/import`, form)
  },
  // 带鉴权导出
  exportBlob: (id, params) => fetchBlob(`/api/tables/${id}/export`, params),
  // 带响应头的导出（用于显示总行数与大数据量提示）
  exportBlobWithMeta: (id, params) =>
    fetchBlobWithMeta(`/api/tables/${id}/export`, params),
  // 导入模板（表头与字段一致，响应头含附件/日期填写提示）
  templateBlob: (id, params) =>
    fetchBlobWithMeta(`/api/tables/${id}/template`, params),
  // 行附件列表
  attachments: (id, rowId) =>
    client.get(`/tables/${id}/rows/${rowId}/attachments`),
  // 上传附件
  uploadAttachment: (id, rowId, fieldId, file) => {
    const form = new FormData()
    // fieldId 为空表示默认附件槽位，由后端落 field_id=NULL
    if (fieldId) form.append('field_id', fieldId)
    form.append('file', file)
    return client.post(`/tables/${id}/rows/${rowId}/attachments`, form)
  },
  // 删除附件
  deleteAttachment: (id, rowId, attachmentId) =>
    client.delete(`/tables/${id}/rows/${rowId}/attachments/${attachmentId}`),
  // 带鉴权下载附件
  downloadAttachment: (id, rowId, attachmentId) =>
    fetchBlob(`/api/tables/${id}/rows/${rowId}/attachments/${attachmentId}/download`),
}
