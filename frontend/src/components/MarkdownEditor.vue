<template>
  <div ref="host" class="md-editor" data-test="md-editor" />
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Vditor from 'vditor'
import 'vditor/dist/index.css'

// Markdown 所见即所得编辑器：封装 Vditor 生命周期与离线资源路径
const props = defineProps({
  modelValue: { type: String, default: '' },
  documentId: { type: [String, Number], default: '' },
})
const emit = defineEmits(['update:modelValue'])

const host = ref(null)
let vditor = null
// 外部同步内容时置位，避免 setValue 触发的 input 回调再次上抛
let syncing = false

/**
 * 归一化 Markdown 末尾空白。
 *
 * Vditor 会在文末补 \n；不归一化会导致"用户没改却提示未保存"。
 *
 * @param {string} value 原始 Markdown
 * @returns {string} 去掉末尾空白后的文本
 */
function normalizeMarkdown(value) {
  return String(value ?? '').replace(/\s+$/, '')
}

/**
 * 取编辑器最新 Markdown；未初始化时回落到 prop。
 *
 * @returns {string} Markdown 正文
 */
function getValue() {
  return normalizeMarkdown(vditor ? vditor.getValue() : props.modelValue)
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

onMounted(() => {
  vditor = new Vditor(host.value, {
    cdn: '/assets/vditor',
    lang: 'zh_CN',
    mode: 'wysiwyg',
    height: '100%',
    minHeight: 420,
    value: props.modelValue,
    cache: { enable: false },
    counter: { enable: true, type: 'text' },
    toolbar: [
      'headings', 'bold', 'italic', 'strike', '|',
      'list', 'ordered-list', 'check', '|',
      'quote', 'line', 'code', 'inline-code', '|',
      'table', 'link', '|',
      'undo', 'redo', 'fullscreen',
    ],
    input: (value) => {
      if (syncing) return
      const next = normalizeMarkdown(value)
      // 归一化后与当前值相同则不上抛，避免"没改却变脏"
      if (next === normalizeMarkdown(props.modelValue)) return
      emit('update:modelValue', next)
    },
    after: markEditableRegion,
  })
})

watch(
  () => props.modelValue,
  (next) => {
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
  if (vditor) {
    vditor.destroy()
    vditor = null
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
