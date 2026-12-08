import client, { fetchBlob } from './client'

export const documentsApi = {
  // 新建文档 + 首个版本
  create: (parentId, title, file, description = '') => {
    const form = new FormData()
    form.append('parent_id', parentId)
    form.append('title', title)
    form.append('description', description)
    form.append('file', file)
    return client.post('/documents', form)
  },
  // 文档详情
  get: (id) => client.get(`/documents/${id}`),
  // 改标题/说明
  update: (id, payload) => client.put(`/documents/${id}`, payload),
  // 软删除
  remove: (id) => client.delete(`/documents/${id}`),
  // 上传新版本
  uploadVersion: (id, file) => {
    const form = new FormData()
    form.append('file', file)
    return client.post(`/documents/${id}/versions`, form)
  },
  // 回滚
  rollback: (id, versionId) =>
    client.post(`/documents/${id}/versions/${versionId}/rollback`),
  // 带鉴权下载指定版本
  downloadBlob: (id, versionId) =>
    fetchBlob(`/api/documents/${id}/versions/${versionId}/download`),
  // 带鉴权预览指定版本
  previewBlob: (id, versionId) =>
    fetchBlob(`/api/documents/${id}/versions/${versionId}/preview`),
  // 内置编辑保存
  saveContent: (id, content) =>
    client.put(`/documents/${id}/content`, { content }),
  /**
   * 上传 Markdown 内嵌图片。
   *
   * @param {string|number} id 文档 ID
   * @param {File} file 图片文件
   * @returns {Promise<object>} 含 image.name/size/mime/url 的响应
   */
  uploadImage: (id, file) => {
    const form = new FormData()
    form.append('file', file)
    return client.post(`/documents/${id}/images`, form)
  },
  /**
   * 为文档已有图片批量换发签名 URL。
   *
   * @param {string|number} id 文档 ID
   * @returns {Promise<object>} 含 images.name/url 列表的响应
   */
  resignImages: (id) => client.post(`/documents/${id}/images/sign`),
}
