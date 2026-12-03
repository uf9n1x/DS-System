import { defineStore } from 'pinia'
import { documentsApi } from '../api/documents'

// 文档状态：详情、当前预览版本与编辑内容
export const useDocumentStore = defineStore('document', {
  state: () => ({
    document: null,
    selectedVersionId: null,
    content: '',
    loading: false,
  }),
  actions: {
    // 加载文档详情
    async load(documentId) {
      this.loading = true
      try {
        const response = await documentsApi.get(documentId)
        this.document = response.data.document
        this.selectedVersionId = this.document.current_version?.id || null
        this.content = this.document.current_version?.content_text || ''
      } finally {
        this.loading = false
      }
    },
    // 选择历史版本
    selectVersion(versionId) {
      this.selectedVersionId = versionId
    },
  },
})
