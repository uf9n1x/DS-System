<template>
  <div class="document">
    <header class="document__head">
      <div class="document__title-group">
        <h1 class="document__title">{{ store.document?.title || '文档' }}</h1>
        <span v-if="store.document?.permission" class="document__badge">{{ permissionLabel }}</span>
      </div>
      <div class="document__actions">
        <button type="button" class="button pressable button--primary" @click="downloadCurrent">下载</button>
        <button
          v-if="canEdit && !store.document?.is_pdf"
          type="button"
          class="button pressable button--ghost"
          @click="uploadVersion"
        >
          新版本
        </button>
        <button
          v-if="hasMoreActions"
          type="button"
          class="button pressable button--ghost"
          :aria-expanded="moreOpen"
          aria-haspopup="menu"
          @click="moreOpen = !moreOpen"
        >
          更多
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path d="M6 9l6 6 6-6" />
          </svg>
        </button>
        <div v-if="moreOpen" class="document__menu" role="menu">
          <button v-if="canEdit" type="button" role="menuitem" @click="run(rename)">重命名</button>
          <button
            v-if="canManage"
            type="button"
            role="menuitem"
            class="is-danger"
            @click="run(remove)"
          >
            删除
          </button>
        </div>
      </div>
    </header>

    <p v-if="store.document?.extract_status === 'failed'" class="document__warning">
      正文索引失败，全文搜索可能不完整
    </p>

    <div v-if="store.loading || loadPending" class="document__loading" aria-hidden="true">
      <div class="document__skeleton" />
      <div class="document__skeleton document__skeleton--side" />
    </div>
    <div
      v-else
      class="document__body"
      :class="{ 'is-drop-active': canEdit && versionDragActive }"
      v-on="canEdit ? versionDropHandlers : {}"
    >
      <div
        v-if="versionDragActive"
        class="document__drop-hint"
        data-test="version-drop-hint"
      >
        松开以上传新版本
      </div>
      <DocumentReader
        ref="readerRef"
        :model-value="store.content"
        :document="store.document"
        :version="currentVersion"
        :version-id="currentVersion?.id"
        :preview-url="previewUrl"
        @download="downloadCurrent"
        @save="saveContent"
      />
      <VersionTimeline
        :versions="store.document?.versions || []"
        :current-id="store.document?.current_version?.id"
        :selected-id="store.selectedVersionId"
        :can-manage="canManage"
        @select="selectVersion"
        @rollback="rollback"
        @download="downloadVersion"
      />
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { documentsApi } from '../api/documents'
import { errorMessage, saveBlob } from '../api/client'
import { permissionLabel as toPermissionLabel } from '../utils/permission'
import { useDocumentStore } from '../store/document'
import { useTreeStore } from '../store/tree'
import { useUiStore } from '../store/ui'
import DocumentReader from '../components/DocumentReader.vue'
import VersionTimeline from '../components/VersionTimeline.vue'

// 文档页：左侧阅读、右侧版本时间线
const props = defineProps({ documentId: { type: String, required: true } })
const route = useRoute()
const router = useRouter()
const store = useDocumentStore()
const treeStore = useTreeStore()
const ui = useUiStore()
const moreOpen = ref(false)
// 拖拽新版本时的高亮状态
const versionDragActive = ref(false)

const currentVersion = computed(() =>
  store.document?.versions?.find((item) => item.id === store.selectedVersionId)
  || store.document?.current_version
)
const canEdit = computed(() =>
  ['edit', 'manage'].includes(store.document?.permission)
)
const canManage = computed(() => store.document?.permission === 'manage')
// 只读用户没有菜单动作时不渲染“更多”，避免点开空菜单
const hasMoreActions = computed(() => canEdit.value || canManage.value)
const permissionLabel = computed(() => toPermissionLabel(store.document?.permission))
const previewUrl = ref('')
let previewObjectUrl = ''
// 每次预览请求自增；异步返回后据此丢弃被版本/文档切换淘汰的旧响应
let previewGeneration = 0
// 加载、预览与换签全部完成前保持骨架屏，禁止提前进入编辑
const loadPending = ref(true)
// 每次加载自增，用于丢弃路由/版本切换后返回的旧响应
let loadGeneration = 0
// 文档阅读器暴露的脏状态与版本切换确认能力
const readerRef = ref(null)

// 仅在可编辑时挂载拖拽事件，只读用户不接收 drop
const versionDropHandlers = {
  dragover: onVersionDragOver,
  dragleave: onVersionDragLeave,
  drop: onVersionDrop,
}

/**
 * 返回文件名的小写扩展名（不含点），无扩展名时返回空串。
 *
 * @param {string} name 原始文件名
 * @returns {string} 小写扩展名
 */
function extensionOf(name) {
  const match = /\.([^.]+)$/.exec(name || '')
  return match ? match[1].toLowerCase() : ''
}

/**
 * 判断两个文件名是否属于同一扩展名（忽略大小写）。
 * 任一方没有扩展名时视为不匹配，避免空扩展名被误判为一致。
 *
 * @param {string} filenameA 第一个文件名
 * @param {string} filenameB 第二个文件名
 * @returns {boolean} 扩展名是否一致
 */
function sameExtension(filenameA, filenameB) {
  const extension = extensionOf(filenameA)
  return extension !== '' && extension === extensionOf(filenameB)
}

/**
 * 拖拽进入版本区域：阻止默认行为，浏览器才允许 drop。
 *
 * @param {DragEvent} event 拖拽事件
 * @returns {void}
 */
function onVersionDragOver(event) {
  if (!canEdit.value) return
  event.preventDefault()
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy'
  versionDragActive.value = true
}

/**
 * 拖拽离开版本区域：仅当真正离开容器时清除高亮。
 *
 * @param {DragEvent} event 拖拽事件
 * @returns {void}
 */
function onVersionDragLeave(event) {
  if (!canEdit.value) return
  const nextTarget = event.relatedTarget
  if (nextTarget && event.currentTarget?.contains(nextTarget)) return
  versionDragActive.value = false
}

/**
 * 放下文件：单文件且扩展名一致时上传为新版本，其余情况只提示不处理。
 *
 * @param {DragEvent} event drop 事件
 * @returns {Promise<void>}
 */
async function onVersionDrop(event) {
  if (!canEdit.value) return
  event.preventDefault()
  versionDragActive.value = false
  const files = Array.from(event.dataTransfer?.files || [])
  if (!files.length) return

  if (files.length > 1) {
    ui.toast('一次只能上传一个新版本', 'error')
    return
  }
  if (store.document?.is_pdf) {
    ui.toast('PDF 文档不可上传新版本', 'error')
    return
  }

  const [file] = files
  const baseName = currentVersion.value?.filename
    || store.document?.current_version?.filename
    || ''
  if (!sameExtension(file.name, baseName)) {
    ui.toast(`新版本必须与原文件类型一致（.${extensionOf(baseName)}）`, 'error')
    return
  }

  try {
    await documentsApi.uploadVersion(props.documentId, file)
    await Promise.all([load(), treeStore.refresh()])
  } catch (error) {
    ui.toast(errorMessage(error, '上传失败'), 'error')
  }
}

/**
 * 判断异步换签响应是否仍属于当前文档、版本与加载代次。
 *
 * @param {number} generation 请求发起时的加载代次
 * @param {string} documentId 请求发起时的文档 ID
 * @param {number|string|null} selectedVersionId 请求发起时选中的版本
 * @param {number|string|null} currentVersionId 请求发起时的当前版本
 * @returns {boolean} 上下文仍一致时为 true
 */
function isCurrentSignatureContext(
  generation, documentId, selectedVersionId, currentVersionId,
) {
  return generation === loadGeneration
    && String(props.documentId) === String(documentId)
    && String(store.selectedVersionId) === String(selectedVersionId)
    && String(store.document?.current_version?.id) === String(currentVersionId)
}

/**
 * 在行内代码之外执行文本替换。
 *
 * 按反引号长度匹配结束标记，避免把 `...` 包裹的示例 URL 改掉。
 *
 * @param {string} line 单行正文
 * @param {(segment: string) => string} replacer 普通文本替换器
 * @returns {string} 替换后的行
 */
function replaceOutsideInlineCode(line, replacer) {
  let result = ''
  let index = 0
  let plainStart = 0
  while (index < line.length) {
    if (line[index] !== '`') {
      index += 1
      continue
    }
    let run = 1
    while (line[index + run] === '`') run += 1
    const marker = '`'.repeat(run)
    const end = line.indexOf(marker, index + run)
    if (end === -1) {
      index += run
      continue
    }
    result += replacer(line.slice(plainStart, index))
    result += line.slice(index, end + run)
    index = end + run
    plainStart = index
  }
  result += replacer(line.slice(plainStart))
  return result
}

/**
 * 替换正文中的签名图片 URL，跳过 fenced code block 与行内代码。
 *
 * @param {string} content Markdown 正文
 * @param {Map<string, string>} urlByName 文件名到新签名 URL 的映射
 * @param {number|string} documentId 当前文档 ID；只替换属于该文档的图片
 * @returns {string} 替换后的正文
 */
function replaceSignedImageUrls(content, urlByName, documentId) {
  let fence = null
  const lines = String(content || '').split('\n')
  const replaced = lines.map((line) => {
    const marker = /^(`{3,}|~{3,})/.exec(line.trimStart())
    if (marker) {
      const char = marker[1][0]
      if (!fence) {
        fence = { char, length: marker[1].length }
        return line
      }
      if (char === fence.char && marker[1].length >= fence.length) {
        fence = null
      }
      return line
    }
    if (fence) return line
    return replaceOutsideInlineCode(line, (segment) => segment.replace(
      /\/api\/documents\/(\d+)\/images\/([A-Za-z0-9_-]+\.(?:png|jpe?g|gif|webp))\?exp=\d+&sig=[0-9a-fA-F]{64}/g,
      (full, urlDocumentId, name) => (
        String(urlDocumentId) === String(documentId)
          ? urlByName.get(name) || full
          : full
      ),
    ))
  })
  return replaced.join('\n')
}

/**
 * 加载文档详情、预览资源，并刷新正文图片签名。
 *
 * 加载完成前保持骨架屏，避免用户提前进入编辑后草稿被换签覆盖。
 *
 * @returns {Promise<void>}
 */
async function load() {
  const generation = ++loadGeneration
  loadPending.value = true
  try {
    await store.load(props.documentId)
    if (generation !== loadGeneration) return
    await refreshPreview()
    if (generation !== loadGeneration) return
    await refreshImageSignatures(generation)
  } catch (error) {
    if (generation === loadGeneration) {
      ui.toast(errorMessage(error, '加载文档失败'), 'error')
    }
  } finally {
    if (generation === loadGeneration) loadPending.value = false
  }
}

/**
 * 进入文档时批量换发图片签名 URL，避免 24 小时过期后正文图片失效。
 *
 * 处理所有可预览的 Markdown/TXT 当前版本（含只读用户）；历史版本只读，不做换签。
 * 响应返回后复核文档、版本与代次，并跳过正在编辑的阅读器。
 * 换签结果只更新展示用内容，不触发保存或生成新版本。
 *
 * @param {number} generation 当前加载代次
 * @returns {Promise<void>}
 */
async function refreshImageSignatures(generation) {
  if (!store.document?.can_preview) return
  const documentId = props.documentId
  const selectedVersionId = store.selectedVersionId
  const currentVersionId = store.document?.current_version?.id
  if (String(selectedVersionId) !== String(currentVersionId)) return
  const filename = store.document?.current_version?.filename || ''
  if (!/\.(md|markdown|txt)$/i.test(filename)) return

  try {
    const { data } = await documentsApi.resignImages(documentId)
    if (!isCurrentSignatureContext(
      generation, documentId, selectedVersionId, currentVersionId,
    )) return
    if (!store.document?.can_preview) return
    if (readerRef.value?.isEditing?.()) return

    const urlByName = new Map(
      (data.images || []).map((item) => [item.name, item.url])
    )
    const content = store.content || ''
    const next = replaceSignedImageUrls(content, urlByName, documentId)
    if (next !== content) store.content = next
  } catch {
    // 换签失败不阻断阅读，正文与旧链接保持原样
  }
}

// 预览同样需要鉴权，取回 Blob 后转成本地 URL
async function refreshPreview() {
  const generation = ++previewGeneration
  releasePreview()
  const versionId = currentVersion.value?.id
  if (!versionId) return
  try {
    const blob = await documentsApi.previewBlob(props.documentId, versionId)
    // 快速切换版本/文档时，旧预览响应不得创建或覆盖当前预览 URL
    if (generation !== previewGeneration) return
    if (String(currentVersion.value?.id) !== String(versionId)) return
    previewObjectUrl = URL.createObjectURL(blob)
    previewUrl.value = previewObjectUrl
  } catch {
    if (generation === previewGeneration) previewUrl.value = ''
  }
}

// 释放上一个预览地址，避免内存泄漏
function releasePreview() {
  if (previewObjectUrl) {
    URL.revokeObjectURL(previewObjectUrl)
    previewObjectUrl = ''
  }
}

watch(() => store.selectedVersionId, refreshPreview)

// 上传新版本
function uploadVersion() {
  if (!canEdit.value) return
  if (store.document?.is_pdf) {
    ui.toast('PDF 文档不可上传新版本', 'error')
    return
  }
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

// 下载当前版本
async function downloadCurrent() {
  await downloadVersion(currentVersion.value)
}

// 下载指定版本
async function downloadVersion(version) {
  if (!version?.id) return
  try {
    const blob = await documentsApi.downloadBlob(props.documentId, version.id)
    saveBlob(blob, version.filename || 'download')
  } catch (error) {
    ui.toast(errorMessage(error, '下载失败'), 'error')
  }
}

// 内置编辑保存
async function saveContent(content) {
  try {
    await documentsApi.saveContent(props.documentId, content)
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
    message: `回滚到 v${version.version_no} 并生成新版本？`,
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

// 切换版本前先询问阅读器：编辑态有未保存内容时由阅读器弹确认
async function selectVersion(versionId) {
  if (readerRef.value?.requestVersionChange) {
    const allowed = await readerRef.value.requestVersionChange(versionId)
    if (!allowed) return
  }
  store.selectVersion(versionId)
}

// 重命名
async function rename() {
  const title = await ui.prompt({
    title: '重命名',
    label: '标题',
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

// 菜单动作统一关闭菜单
function run(action) {
  moreOpen.value = false
  action()
}

// 点击空白处关闭更多菜单
function onDocumentClick(event) {
  if (!event.target.closest('.document__actions')) {
    moreOpen.value = false
  }
}

watch(() => route.params.documentId, load)
onMounted(() => {
  document.addEventListener('click', onDocumentClick)
  load()
})
onBeforeUnmount(() => {
  document.removeEventListener('click', onDocumentClick)
  // 令未返回的预览响应失效，避免卸载后创建无人释放的 ObjectURL
  previewGeneration += 1
  releasePreview()
})

defineExpose({ sameExtension, onVersionDrop, load })
</script>

<style scoped>
.document {
  display: flex;
  height: 100%;
  min-height: 0;
  flex-direction: column;
  gap: var(--space-4);
}

.document__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
}

.document__title-group {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  min-width: 0;
}

.document__title {
  overflow: hidden;
  font-size: var(--text-2xl);
  font-weight: 600;
  letter-spacing: -0.01em;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.document__badge {
  padding: 2px 9px;
  border: 1px solid var(--line);
  border-radius: var(--radius-xs);
  background: var(--paper-sunken);
  font-size: 11px;
  color: var(--ink-soft);
}

.document__actions {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.button {
  display: inline-flex;
  height: 40px;
  align-items: center;
  gap: 6px;
  padding: 0 16px;
  border-radius: var(--radius-sm);
  font-size: var(--text-sm);
  font-weight: 500;
}

.button svg {
  width: 14px;
  height: 14px;
}

.button--primary {
  background: var(--accent);
  color: var(--paper-raised);
}

.button--ghost {
  border: 1px solid var(--line-strong);
  background: transparent;
  color: var(--ink);
}

.button--ghost:hover {
  color: var(--ink);
  background: var(--paper-sunken);
}

.document__menu {
  position: absolute;
  top: calc(100% + 6px);
  right: 0;
  z-index: 20;
  display: flex;
  width: 140px;
  flex-direction: column;
  padding: 5px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  box-shadow: var(--shadow-2);
}

.document__menu button {
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  text-align: left;
  font-size: var(--text-sm);
  color: var(--ink);
}

.document__menu button:hover {
  background: var(--accent-soft);
}

.document__menu button.is-danger {
  color: var(--danger);
}

.document__warning {
  font-size: var(--text-xs);
  color: var(--warning);
}

.document__body {
  position: relative;
  display: grid;
  flex: 1;
  min-height: 0;
  grid-template-columns: minmax(0, 1fr) clamp(240px, 20vw, 300px);
  gap: var(--space-5);
  align-items: stretch;
}

.document__body.is-drop-active {
  outline: 2px dashed var(--accent);
  outline-offset: 4px;
}

.document__drop-hint {
  position: absolute;
  top: 12px;
  left: 50%;
  z-index: 5;
  padding: 8px 16px;
  border: 1px dashed var(--accent);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  box-shadow: var(--shadow-2);
  font-size: var(--text-sm);
  color: var(--accent-strong);
  pointer-events: none;
  transform: translateX(-50%);
}

.document__loading {
  display: grid;
  flex: 1;
  min-height: 0;
  grid-template-columns: minmax(0, 1fr) clamp(240px, 20vw, 300px);
  gap: var(--space-5);
}

.document__skeleton {
  height: 520px;
  border-radius: var(--radius-sm);
  background: linear-gradient(
    90deg,
    var(--paper-sunken),
    var(--paper-raised),
    var(--paper-sunken)
  );
  background-size: 200% 100%;
  animation: document-shimmer 1.4s linear infinite;
}

.document__skeleton--side {
  height: 320px;
}

@keyframes document-shimmer {
  from { background-position: 200% 0; }
  to { background-position: -200% 0; }
}

@media (max-width: 1023px) {
  .document {
    height: auto;
  }

  .document__body,
  .document__loading {
    flex: none;
    grid-template-columns: 1fr;
  }
}

@media (max-width: 767px) {
  .document__title {
    font-size: var(--text-xl);
  }

  .document__actions {
    width: 100%;
  }

  .document__actions .button {
    flex: 1;
    justify-content: center;
  }
}

@media (prefers-reduced-motion: reduce) {
  .document__skeleton {
    animation: none;
  }
}
</style>
