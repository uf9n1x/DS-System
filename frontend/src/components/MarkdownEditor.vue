<template>
  <div ref="host" class="md-editor" data-test="md-editor" />
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Vditor from 'vditor'
import 'vditor/dist/index.css'
import { documentsApi } from '../api/documents'
import { errorMessage } from '../api/client'

// Markdown 所见即所得编辑器：封装 Vditor 生命周期与离线资源路径
const props = defineProps({
  modelValue: { type: String, default: '' },
  documentId: { type: [String, Number], default: '' },
  versionId: { type: [String, Number], default: '' },
})
const emit = defineEmits(['update:modelValue'])

const host = ref(null)
let vditor = null
// Vditor 构造后仍需异步加载 i18n 与 lute，after 回调到达前内部对象不可用
let ready = false
// 初始化完成前收到的最新外部值，ready 后再统一同步，避免竞态丢更新
let pendingValue = null
let disposed = false
// 外部同步内容时置位，避免 setValue 触发的 input 回调再次上抛
let syncing = false

const MAX_UPLOAD_BYTES = 5 * 1024 * 1024
const ALLOWED_IMAGE_EXTENSIONS = new Set(['png', 'jpg', 'jpeg', 'gif', 'webp'])
const ALLOWED_IMAGE_TYPES = new Set([
  'image/png',
  'image/jpeg',
  'image/jpg',
  'image/gif',
  'image/webp',
])

/**
 * 归一化 Markdown 末尾自动换行。
 *
 * Vditor 会在文末补 \n；只去掉末尾连续换行能避免"用户没改却提示未保存"，
 * 同时保留行末两个空格（硬换行）、制表符与代码块内部空行。
 *
 * @param {string} value 原始 Markdown
 * @returns {string} 去掉末尾连续换行后的文本
 */
function normalizeMarkdown(value) {
  return String(value ?? '').replace(/(?:\r?\n)+$/, '')
}

/**
 * 取编辑器最新 Markdown；未 ready 时回落到 prop，避免访问未就绪内部对象。
 *
 * @returns {string} Markdown 正文
 */
function getValue() {
  if (!ready || !vditor) return normalizeMarkdown(props.modelValue)
  return normalizeMarkdown(vditor.getValue())
}

/**
 * 给可编辑区域补上读屏标签。
 *
 * Vditor 生成的 contenteditable 没有业务语义标签，保留 aria-label="正文"
 * 也能兼容既有 E2E 对编辑区域的定位约定。
 */
function markEditableRegion() {
  const editable = host.value?.querySelector('[contenteditable="true"]')
  if (editable) editable.setAttribute('aria-label', '正文')
}

/**
 * 把初始化期间积压的外部值同步到编辑器。
 *
 * 仅允许在 ready 后调用；同步过程使用 syncing 包裹，防止 setValue
 * 触发 input 回调形成回环。
 */
function applyPendingValue() {
  if (!ready || !vditor || pendingValue === null) return
  const next = pendingValue
  pendingValue = null
  if (normalizeMarkdown(next) === normalizeMarkdown(vditor.getValue())) return
  syncing = true
  try {
    vditor.setValue(next || '')
  } finally {
    syncing = false
  }
}

/**
 * 取文件名的小写扩展名（不含点）。
 *
 * @param {string} name 文件名
 * @returns {string} 小写扩展名，无扩展名时为空串
 */
function imageExtension(name) {
  const match = /\.([^.]+)$/.exec(name || '')
  return match ? match[1].toLowerCase() : ''
}

/**
 * 判断上传文件是否符合插图白名单。
 *
 * @param {File} file 待上传文件
 * @returns {boolean} 扩展名合法且 MIME 为空或属于允许集合
 */
function isAllowedImageFile(file) {
  if (!ALLOWED_IMAGE_EXTENSIONS.has(imageExtension(file?.name))) return false
  const type = String(file?.type || '').toLowerCase()
  return !type || ALLOWED_IMAGE_TYPES.has(type)
}

/**
 * 生成 Markdown 图片 alt 文本，转义方括号并压平换行。
 *
 * @param {string} filename 原始文件名
 * @returns {string} 可安全放入 `![alt](url)` 的文本
 */
function imageAltText(filename) {
  const base = String(filename || '').replace(/\.[^.]+$/, '') || '图片'
  return base
    .replace(/\\/g, '\\\\')
    .replace(/\[/g, '\\[')
    .replace(/\]/g, '\\]')
    .replace(/[\r\n]+/g, ' ')
    .trim() || '图片'
}

/**
 * 把编辑器最新内容同步给父组件，供脏标记与保存流程使用。
 *
 * @returns {void}
 */
function syncEditorValue() {
  if (!vditor) return
  const next = normalizeMarkdown(vditor.getValue())
  if (next === normalizeMarkdown(props.modelValue)) return
  emit('update:modelValue', next)
}

/**
 * 上传一张 Markdown 内嵌图片并插入到正文。
 *
 * Vditor 4.0.1 的 upload/index.ts 会将 handler 返回的字符串视为错误提示，
 * 因此成功时必须返回 null，并在此处显式插入图片、同步正文。
 *
 * @param {File[]} files Vditor 传入的文件列表
 * @returns {Promise<string|null>} 失败文案；成功返回 null
 */
async function handleUpload(files) {
  const file = files?.[0]
  if (!file) return '未选择图片'
  if (file.size > MAX_UPLOAD_BYTES) return '单张图片不能超过 5MB'
  if (!isAllowedImageFile(file)) return '只允许 png/jpg/jpeg/gif/webp 图片'
  const startedDocumentId = props.documentId
  const startedVersionId = props.versionId
  try {
    const { data } = await documentsApi.uploadImage(props.documentId, file)
    const url = data?.image?.url
    if (typeof url !== 'string' || !url) return '图片上传失败'
    if (disposed) return null
    // 上传期间切换文档或版本时，旧响应不得插入新编辑器
    if (String(props.documentId) !== String(startedDocumentId)) return null
    if (String(props.versionId) !== String(startedVersionId)) return null
    if (!ready || !vditor) return '编辑器尚未就绪'

    const markdown = `![${imageAltText(file.name)}](${url})`
    syncing = true
    try {
      vditor.insertMD(markdown)
    } finally {
      syncing = false
    }
    syncEditorValue()
    return null
  } catch (error) {
    return errorMessage(error, '图片上传失败')
  }
}

/**
 * Vditor 初始化完成回调。
 *
 * 若组件在 ready 前已卸载，此时内部对象才具备销毁条件，直接销毁且不再同步内容；
 * 否则标记 ready、补读屏标签，并处理初始化期间积压的最新外部值。
 */
function handleReady() {
  if (disposed) {
    if (vditor) {
      vditor.destroy()
      vditor = null
    }
    return
  }
  ready = true
  markEditableRegion()
  applyPendingValue()
}

onMounted(() => {
  disposed = false
  vditor = new Vditor(host.value, {
    cdn: '/assets/vditor',
    lang: 'zh_CN',
    mode: 'wysiwyg',
    height: '100%',
    minHeight: 420,
    value: props.modelValue,
    cache: { enable: false },
    counter: { enable: true, type: 'text' },
    upload: {
      accept: 'image/png,image/jpeg,image/gif,image/webp',
      max: 5 * 1024 * 1024,
      multiple: false,
      handler: handleUpload,
    },
    toolbar: [
      'headings', 'bold', 'italic', 'strike', '|',
      'list', 'ordered-list', 'check', '|',
      'quote', 'line', 'code', 'inline-code', '|',
      'table', 'link', 'upload', '|',
      'undo', 'redo', 'fullscreen',
    ],
    input: (value) => {
      if (syncing) return
      const next = normalizeMarkdown(value)
      // 归一化后与当前值相同则不上抛，避免"没改却变脏"
      if (next === normalizeMarkdown(props.modelValue)) return
      emit('update:modelValue', next)
    },
    after: handleReady,
  })
})

watch(
  () => props.modelValue,
  (next) => {
    if (disposed) return
    if (!ready) {
      pendingValue = next ?? ''
      return
    }
    if (!vditor) return
    if (normalizeMarkdown(next) === normalizeMarkdown(vditor.getValue())) return
    syncing = true
    try {
      vditor.setValue(next || '')
    } finally {
      syncing = false
    }
  },
)

onBeforeUnmount(() => {
  disposed = true
  pendingValue = null
  if (ready && vditor) {
    vditor.destroy()
    vditor = null
    ready = false
  }
})

defineExpose({ getValue })
</script>

<style scoped>
.md-editor {
  height: 100%;
  min-height: 460px;
}

.md-editor :deep(.vditor) {
  border: 0;
  background: transparent;
  --panel-background-color: var(--paper-raised);
  --textarea-background-color: var(--paper-raised);
  --toolbar-background-color: var(--paper-raised);
  --border-color: var(--rule);
  --second-border-color: var(--rule);
  --textarea-text-color: var(--ink);
  --toolbar-icon-color: var(--ink-soft);
  --toolbar-icon-hover-color: var(--accent);
}

.md-editor :deep(.vditor-reset) {
  font-family: var(--font-serif);
  font-size: 16.5px;
  line-height: 1.9;
  color: var(--ink);
}

/* Vditor 默认工具按钮仅 25px 宽且清空焦点环，这里扩到可点击目标下限 */
.md-editor :deep(.vditor-toolbar__item) {
  min-width: 44px;
  min-height: 44px;
}

.md-editor :deep(.vditor-toolbar__item .vditor-tooltipped) {
  /* 上传按钮的 tooltipped 是 <label>，默认 display:block 会让内部 SVG
     贴上边缘，比其它工具高 15px；统一用 flex 垂直居中。 */
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-width: 44px;
  height: 44px;
  min-height: 44px;
  padding: 0 8px;
}

/*
 * 上传按钮是叠加在图标上的 <input type="file">，Vditor 默认只给 25px 宽、
 * top:0，而我们的按钮已扩到 44px 高。不同步输入框尺寸会让它只覆盖左上角，
 * 视觉上图标比其它工具高半格。这里让它铺满整个 44px 可点击区。
 */
.md-editor :deep(.vditor-toolbar__item input[type="file"]) {
  width: 100%;
  min-width: 44px;
  height: 44px;
  top: 0;
  left: 0;
}

.md-editor :deep(.vditor-toolbar__item .vditor-tooltipped:focus),
.md-editor :deep(.vditor-toolbar__item .vditor-tooltipped:focus-visible) {
  outline: 2px solid var(--accent) !important;
  outline-offset: 2px !important;
}
</style>
