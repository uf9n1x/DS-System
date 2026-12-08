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
 * 上传一张 Markdown 内嵌图片并返回可插入正文的签名 URL。
 *
 * Vditor 要求上传回调失败时返回字符串文案而非抛出异常；
 * 成功时返回的 URL 会被编辑器直接写入图片节点。
 *
 * @param {File[]} files Vditor 传入的文件列表
 * @returns {Promise<string>} 签名图片 URL 或错误文案
 */
async function handleUpload(files) {
  const file = files?.[0]
  if (!file) return '未选择图片'
  try {
    const { data } = await documentsApi.uploadImage(props.documentId, file)
    return data.image.url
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
</style>
