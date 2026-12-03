<template>
  <div class="space-y-4">
    <div class="flex items-start justify-between gap-4">
      <div>
        <h1 class="text-xl font-semibold">{{ store.document?.title }}</h1>
        <p class="mt-1 text-sm text-slate-500">{{ store.document?.description }}</p>
        <p v-if="store.document?.extract_status === 'failed'"
           class="mt-1 text-xs text-warning-600">
          正文索引失败，全文搜索可能搜不到该文档内容
        </p>
      </div>
      <div class="flex flex-wrap gap-2">
        <a class="btn-secondary" :href="downloadUrl" target="_blank">下载并编辑</a>
        <button v-if="canEdit && !store.document?.is_pdf" class="btn-secondary" @click="uploadVersion">
          上传新版本
        </button>
        <button v-if="canEdit" class="btn-secondary" @click="rename">重命名</button>
        <button v-if="canManage" class="btn-danger" @click="remove">删除</button>
      </div>
    </div>

    <div class="grid grid-cols-1 gap-4 lg:grid-cols-[1fr_280px]">
      <div class="rounded-lg border border-slate-200 bg-white p-4">
        <div class="mb-3 flex items-center justify-between">
          <span class="text-sm font-medium text-slate-700">预览</span>
          <span class="text-xs text-slate-400">{{ currentVersion?.filename }}</span>
        </div>
        <div v-if="store.loading" class="py-10 text-center text-sm text-slate-400">加载中…</div>
        <template v-else>
          <textarea
            v-if="store.document?.can_edit_text"
            v-model="store.content"
            class="h-[60vh] w-full rounded border border-slate-200 p-3 font-mono text-sm"
          ></textarea>
          <div v-else-if="isImage" class="flex justify-center">
            <img :src="previewUrl" class="max-h-[60vh] rounded" alt="预览" />
          </div>
          <iframe
            v-else-if="isPdf || isDocx"
            :src="previewUrl"
            class="h-[60vh] w-full rounded border border-slate-200"
          ></iframe>
          <EmptyState v-else text="该类型不支持在线预览，请下载查看">
            <a class="btn-secondary mt-3" :href="downloadUrl" target="_blank">下载文件</a>
          </EmptyState>
        </template>
        <div v-if="store.document?.can_edit_text" class="mt-3 text-right">
          <button class="btn-primary" @click="saveContent">保存并生成新版本</button>
        </div>
      </div>

      <div class="rounded-lg border border-slate-200 bg-white p-4">
        <h3 class="text-sm font-medium text-slate-700">历史版本</h3>
        <div class="mt-2 space-y-2">
          <div
            v-for="version in store.document?.versions || []"
            :key="version.id"
            class="rounded border px-2 py-2 text-xs"
            :class="version.id === store.selectedVersionId ? 'border-primary-300 bg-primary-50' : 'border-slate-200'"
          >
            <button class="block w-full text-left" @click="store.selectVersion(version.id)">
              v{{ version.version_no }} · {{ version.created_at?.slice(0, 16) }}
            </button>
            <div class="mt-1 flex gap-2 text-primary-600">
              <a :href="versionDownloadUrl(version.id)" target="_blank">下载</a>
              <button v-if="canManage && version.id !== store.document?.current_version?.id"
                      @click="rollback(version)">
                回滚
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { documentsApi } from '../api/documents'
import { errorMessage } from '../api/client'
import { useDocumentStore } from '../store/document'
import { useTreeStore } from '../store/tree'
import { useUiStore } from '../store/ui'
import EmptyState from '../components/EmptyState.vue'

// 文档页：预览、版本、回滚与内置编辑
const props = defineProps({ documentId: { type: String, required: true } })
const route = useRoute()
const router = useRouter()
const store = useDocumentStore()
const treeStore = useTreeStore()
const ui = useUiStore()

const currentVersion = computed(() =>
  store.document?.versions?.find((item) => item.id === store.selectedVersionId)
  || store.document?.current_version
)
const canEdit = computed(() =>
  ['edit', 'manage'].includes(store.document?.permission)
)
const canManage = computed(() => store.document?.permission === 'manage')
const isPdf = computed(() => currentVersion.value?.filename?.toLowerCase().endsWith('.pdf'))
const isDocx = computed(() => currentVersion.value?.filename?.toLowerCase().endsWith('.docx'))
const isImage = computed(() =>
  /\.(jpe?g|png)$/i.test(currentVersion.value?.filename || '')
)
const previewUrl = computed(() =>
  documentsApi.previewUrl(props.documentId, currentVersion.value?.id)
)
const downloadUrl = computed(() =>
  documentsApi.downloadUrl(props.documentId, currentVersion.value?.id)
)

// 加载文档
async function load() {
  try {
    await store.load(props.documentId)
  } catch (error) {
    ui.toast(errorMessage(error, '加载文档失败'), 'error')
  }
}

// 指定版本下载地址
function versionDownloadUrl(versionId) {
  return documentsApi.downloadUrl(props.documentId, versionId)
}

// 上传新版本
function uploadVersion() {
  const input = document.createElement('input')
  input.type = 'file'
  input.onchange = async () => {
    const file = input.files?.[0]
    if (!file) return
    try {
      await documentsApi.uploadVersion(props.documentId, file)
      await Promise.all([load(), treeStore.refresh()])
    } catch (error) {
      ui.toast(errorMessage(error, '上传失败'), 'error')
    }
  }
  input.click()
}

// 内置编辑保存
async function saveContent() {
  try {
    await documentsApi.saveContent(props.documentId, store.content)
    await load()
    ui.toast('已保存为新版本', 'success')
  } catch (error) {
    ui.toast(errorMessage(error, '保存失败'), 'error')
  }
}

// 回滚到指定版本
async function rollback(version) {
  const confirmed = await ui.confirm({
    title: '回滚版本',
    message: `回滚到 v${version.version_no}？将生成新版本。`,
    confirmText: '回滚',
  })
  if (!confirmed) return
  try {
    await documentsApi.rollback(props.documentId, version.id)
    await load()
  } catch (error) {
    ui.toast(errorMessage(error, '回滚失败'), 'error')
  }
}

// 重命名
async function rename() {
  const title = await ui.prompt({
    title: '重命名文档',
    label: '新标题',
    defaultValue: store.document.title,
  })
  if (!title || title === store.document.title) return
  try {
    await documentsApi.update(props.documentId, { title })
    await Promise.all([load(), treeStore.refresh()])
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

// 删除文档
async function remove() {
  const confirmed = await ui.confirm({
    title: '删除文档',
    message: '删除后进入回收站，确定继续？',
    confirmText: '删除',
    danger: true,
  })
  if (!confirmed) return
  try {
    await documentsApi.remove(props.documentId)
    await treeStore.refresh()
    router.push('/')
  } catch (error) {
    ui.toast(errorMessage(error), 'error')
  }
}

watch(() => route.params.documentId, load)
onMounted(load)
</script>

<style scoped>
.btn-primary {
  padding: 6px 14px;
  border-radius: 6px;
  background: #2563eb;
  color: #fff;
  font-size: 13px;
}
.btn-secondary {
  padding: 6px 14px;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  font-size: 13px;
}
.btn-danger {
  padding: 6px 14px;
  border-radius: 6px;
  background: #dc2626;
  color: #fff;
  font-size: 13px;
}
</style>
