<template>
  <section ref="rootEl" class="reader">
    <header class="reader__head">
      <span class="reader__file">{{ version?.filename || '—' }}</span>
      <button
        v-if="document?.can_edit_text"
        type="button"
        class="reader__edit"
        data-action="edit"
        @click="editing ? cancel() : startEdit()"
      >
        {{ editing ? '取消' : '编辑' }}
      </button>
    </header>

    <div v-if="isImage" class="reader__media">
      <img :src="previewUrl" alt="预览" />
    </div>
    <div v-else-if="isDocxPreview" class="reader__media reader__docx">
      <div v-if="docxError" class="reader__fallback">
        <EmptyState :text="docxError">
          <button type="button" class="reader__download" @click="$emit('download')">下载</button>
        </EmptyState>
      </div>
      <template v-else>
        <div class="reader__docx-body">
          <div ref="docxBody" class="reader__docx-pages" />
          <div ref="docxStyle" class="reader__docx-style" aria-hidden="true" />
        </div>
      </template>
    </div>
    <div
      v-else-if="isPdfPreview"
      :key="`pdf-${document?.id}-${versionId || version?.id}`"
      class="reader__media reader__pdf"
    >
      <div v-if="pdfError" class="reader__fallback">
        <EmptyState :text="pdfError">
          <button type="button" class="reader__download" @click="$emit('download')">下载</button>
        </EmptyState>
      </div>
      <template v-else>
        <p v-if="pdfTruncated" class="reader__note">
          仅预览前 {{ PDF_MAX_PAGES }} 页，共 {{ pdfPageCount }} 页，完整内容请下载查看
        </p>
        <div ref="pdfContainer" class="reader__pdf-pages" />
      </template>
    </div>
    <div v-else-if="isTextPreview" class="reader__text" @input="syncEditorDraft">
      <MarkdownEditor
        v-if="editing && isMarkdown"
        ref="mdEditor"
        v-model="draft"
        :document-id="document?.id"
        :version-id="versionId || version?.id"
      />
      <textarea
        v-else-if="editing"
        v-model="draft"
        class="reader__textarea"
        aria-label="正文"
      />
      <article
        v-else-if="isMarkdown"
        class="reader__prose reader__markdown"
        v-html="renderedMarkdown"
      />
      <pre v-else class="reader__prose">{{ modelValue || '—' }}</pre>
    </div>
    <EmptyState v-else text="该类型不支持在线预览">
      <button type="button" class="reader__download" @click="$emit('download')">下载</button>
    </EmptyState>

    <footer v-if="editing" class="reader__foot">
      <span class="reader__count">{{ draft.length }} 字</span>
      <button
        type="button"
        class="reader__save"
        data-action="save"
        :disabled="editorFailed"
        @click="save"
      >
        保存
      </button>
    </footer>
  </section>
</template>

<script setup>
import {
  computed, defineAsyncComponent, h, nextTick, onBeforeUnmount, ref, watch,
} from 'vue'
import { useUiStore } from '../store/ui'
import EmptyState from './EmptyState.vue'
import { DIRTY_MESSAGE, useDirtyGuard } from '../utils/dirty'
import {
  PDF_MAX_PAGES,
  isDocx,
  isPdf,
  renderDocxTo,
  renderPdf,
} from '../utils/preview'
import { renderMarkdown } from '../utils/markdown'

// 异步编辑器加载失败时禁用保存，避免把旧正文当成新内容提交
const editorFailed = ref(false)

// Markdown 编辑器只在进入编辑态时按需加载，避免 Vditor 主包与样式进入首屏
const MarkdownEditor = defineAsyncComponent({
  loader: () => import('./MarkdownEditor.vue'),
  delay: 0,
  loadingComponent: {
    name: 'MarkdownEditorLoading',
    render: () => h('div', {
      class: 'reader__editor-loading',
      'aria-hidden': 'true',
    }),
  },
  errorComponent: {
    name: 'MarkdownEditorError',
    render: () => h('div', {
      class: 'reader__editor-error',
      role: 'alert',
    }, [
      h('p', null, '编辑器加载失败，请刷新页面后重试'),
      h('button', {
        type: 'button',
        class: 'reader__editor-reload',
        onClick: () => window.location.reload(),
      }, '刷新页面'),
    ]),
  },
  /**
   * 编辑器 chunk 加载失败时自动重试一次，仍失败则展示空占位；
   * 用户取消后重新进入编辑会重新挂载组件，从而再次尝试加载。
   *
   * @param {Error} error 加载异常
   * @param {Function} retry 重试函数
   * @param {Function} fail 标记失败函数
   * @param {number} attempts 已尝试次数
   * @returns {void}
   */
  onError(error, retry, fail, attempts) {
    if (attempts <= 1) {
      retry()
    } else {
      editorFailed.value = true
      fail()
    }
  },
})

// 文档阅读器：图片、PDF/DOCX 内嵌预览与 txt/md 阅读编辑切换
const props = defineProps({
  document: { type: Object, default: null },
  version: { type: Object, default: null },
  versionId: { type: [String, Number], default: '' },
  modelValue: { type: String, default: '' },
  previewUrl: { type: String, default: '' },
})
const emit = defineEmits(['update:modelValue', 'save', 'download'])

const editing = ref(false)
const draft = ref('')
const dirtyGuard = useDirtyGuard('document-reader')
// Markdown 编辑器的组件引用：保存时优先读取其内部实时值
const mdEditor = ref(null)

/**
 * 把 Markdown 编辑器的实时内容同步到草稿。
 *
 * Vditor 的 input 回调默认有 800ms 防抖，若只依赖它，"输入后立即离开"会漏掉
 * 脏标记。原生 input 事件冒泡到阅读器后同步读取 getValue，保证脏状态即时更新。
 *
 * @returns {void}
 */
function syncEditorDraft() {
  if (!editing.value || !isMarkdown.value) return
  const content = mdEditor.value?.getValue?.()
  if (typeof content !== 'string') return
  if (content !== draft.value) draft.value = content
}

const isImage = computed(() => /\.(jpe?g|png)$/i.test(props.version?.filename || ''))
const isDocxPreview = computed(() => isDocx(props.version?.filename))
const isPdfPreview = computed(() => isPdf(props.version?.filename))
// 按当前版本扩展名判断正文类型：md 走渲染，txt 走纯文本
const isMarkdown = computed(() => /\.(md|markdown)$/i.test(props.version?.filename || ''))
const isPlainText = computed(() => /\.txt$/i.test(props.version?.filename || ''))
// 只读用户同样会拿到 can_preview=true，正文预览不再依赖编辑权限
const isTextPreview = computed(() => Boolean(
  props.document?.can_preview && (isMarkdown.value || isPlainText.value)
))
const renderedMarkdown = computed(() => renderMarkdown(props.modelValue))

const docxBody = ref(null)
const docxStyle = ref(null)
const docxError = ref('')
const pdfContainer = ref(null)
const pdfError = ref('')
const pdfPageCount = ref(0)
const pdfTruncated = ref(false)
const rootEl = ref(null)
let pdfHandle = null
let renderToken = 0

/**
 * 把承载预览的滚动容器复位到顶部。
 *
 * 为什么需要：AppLayout 的内容区是常驻的 `overflow-y-auto` 容器，切换文档时
 * 不会重建，滚动位置会沿用上一篇。PDF 从第 1 页渲染但用户看到的是中间某页，
 * 会被误认为"预览不是从头开始"。
 *
 * @returns {void}
 */
function resetPreviewScroll() {
  // 预览容器自身可能就是滚动容器（PDF 的 .reader__media 有 overflow:auto），
  // 因此从它自身开始向上找。不同窗口尺寸下真正滚动的那一层可能是
  // .reader__media，也可能是 AppLayout 的内容区，所以必须全部复位。
  const start = pdfContainer.value || docxBody.value || rootEl.value
  if (!start) return
  let element = start
  while (element) {
    const inline = element.style?.overflowY
    const computed = window.getComputedStyle(element).overflowY
    if (/(auto|scroll)/.test(inline || computed) && element.scrollTop !== 0) {
      element.scrollTop = 0
    }
    element = element.parentElement
  }
  // 文档可能整体滚动（body/html）
  if (window.scrollY > 0) window.scrollTo(0, 0)
}

// 释放上一次 PDF 渲染的资源（规格 3.2 第 4 条：切换版本必须回收内存）
async function releasePdf() {
  if (pdfHandle) {
    const handle = pdfHandle
    pdfHandle = null
    await handle.destroy()
  }
  if (pdfContainer.value) pdfContainer.value.innerHTML = ''
}

// 按当前版本渲染预览：docx 转 HTML，pdf 转 canvas
async function renderPreview() {
  const token = ++renderToken
  if (docxBody.value) docxBody.value.innerHTML = ''
  if (docxStyle.value) docxStyle.value.innerHTML = ''
  docxError.value = ''
  pdfError.value = ''
  pdfPageCount.value = 0
  pdfTruncated.value = false
  await releasePdf()

  if (!props.previewUrl) return
  try {
    const response = await fetch(props.previewUrl)
    const blob = await response.blob()
    if (token !== renderToken) return

    if (isDocxPreview.value) {
      if (!docxBody.value) return
      // 先渲染到临时容器，避免失效渲染在 await 期间污染共享 DOM
      const tempBody = document.createElement('div')
      const tempStyle = document.createElement('div')
      await renderDocxTo(blob, tempBody, tempStyle)
      if (token !== renderToken) return
      const targetBody = docxBody.value
      const targetStyle = docxStyle.value
      if (!targetBody) return
      targetBody.innerHTML = ''
      if (targetStyle) targetStyle.innerHTML = ''
      while (tempBody.firstChild) targetBody.appendChild(tempBody.firstChild)
      if (targetStyle) {
        while (tempStyle.firstChild) targetStyle.appendChild(tempStyle.firstChild)
      }
      return
    }
    if (isPdfPreview.value) {
      await releasePdf()
      if (token !== renderToken || !pdfContainer.value) return
      const handle = await renderPdf(blob, pdfContainer.value, {
        isCancelled: () => token !== renderToken,
      })
      // 渲染期间已切换文档：renderPdf 返回 null，交给新渲染接管
      if (!handle || token !== renderToken) {
        if (handle) await handle.destroy()
        return
      }
      pdfHandle = handle
      pdfPageCount.value = handle.pageCount
      pdfTruncated.value = handle.truncated
      // PDF 的多个 canvas 是逐个 append 的，浏览器滚动锚定（scroll anchoring）
      // 会在内容增长时把视口"钉"在中间，表现为预览从第 N 页开始。
      // 渲染完成后必须再复位一次。
      await nextTick()
      resetPreviewScroll()
    }
  } catch (error) {
    if (token !== renderToken) return
    const message = error?.message || ''
    if (isPdfPreview.value) {
      pdfError.value = message.includes('20MB')
        ? message
        : '无法预览该 PDF，请下载后查看'
    } else if (isDocxPreview.value) {
      docxError.value = message.includes('20MB')
        ? message
        : '无法预览该文档，请下载后查看'
    }
  }
}

// 切换版本或保存成功时同步正文：真正离开编辑态即注销脏标记
watch(
  () => [props.version?.id, props.modelValue],
  () => {
    editing.value = false
    draft.value = props.modelValue
    dirtyGuard.unregister()
  },
  { immediate: true }
)

watch(
  () => [props.version?.id, props.previewUrl, isDocxPreview.value, isPdfPreview.value],
  () => {
    // 切换文档/版本时从头展示，避免沿用上一篇的滚动位置。
    // 等 DOM 就绪再找祖先滚动容器：immediate 首次触发时 ref 尚未挂载。
    nextTick(resetPreviewScroll)
    renderPreview()
  },
  { immediate: true }
)

onBeforeUnmount(() => {
  renderToken += 1
  dirtyGuard.unregister()
  releasePdf()
  if (docxBody.value) docxBody.value.innerHTML = ''
  if (docxStyle.value) docxStyle.value.innerHTML = ''
})

// 进入编辑
function startEdit() {
  if (!props.document?.can_edit_text) return
  editorFailed.value = false
  draft.value = props.modelValue
  editing.value = true
  dirtyGuard.register()
}

// 放弃修改
function cancel() {
  editorFailed.value = false
  draft.value = props.modelValue
  editing.value = false
  dirtyGuard.unregister()
}

// 保存正文
function save() {
  if (editorFailed.value) return
  // 以编辑器实时值为准：input 回调可能因输入法组合未结束而滞后。
  // 非 Markdown（txt）没有 mdEditor，回落到 draft。
  const content = mdEditor.value?.getValue?.() ?? draft.value
  draft.value = content
  emit('update:modelValue', content)
  emit('save', content)
}

/**
 * 版本切换前置检查：编辑态且内容有改动时弹确认。
 *
 * 取消时保持 editing=true 与当前草稿，父组件不得切换版本。
 *
 * @param {number|string} versionId 目标版本 ID
 * @returns {Promise<boolean>} 是否允许切换
 */
async function requestVersionChange(versionId) {
  if (!editing.value || !dirtyGuard.isDirty()) return true
  if (String(versionId) === String(props.version?.id)) return true
  return useUiStore().confirm({
    title: '未保存的修改',
    message: DIRTY_MESSAGE,
    confirmText: '放弃修改离开',
    cancelText: '留在本页',
  })
}

/**
 * 返回阅读器当前是否处于正文编辑态。
 *
 * 父组件在异步换签返回后用它做防御：用户已经在编辑时不得覆盖正文。
 *
 * @returns {boolean} 是否正在编辑
 */
function isEditing() {
  return editing.value
}

// 向父组件暴露版本切换脏检查与编辑态查询
defineExpose({ requestVersionChange, isEditing })

// 内容变化时更新脏标记：与最后保存的正文不同即为脏
watch(draft, (value) => {
  if (!editing.value) return
  if (value === props.modelValue) {
    dirtyGuard.markClean()
  } else {
    dirtyGuard.markDirty()
  }
})
</script>

<style scoped>
.reader {
  display: flex;
  height: 100%;
  min-height: 0;
  flex-direction: column;
  border: 1px solid var(--rule);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  overflow: hidden;
}

.reader__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 24px;
  border-bottom: 1px solid var(--rule);
  background: var(--paper-raised);
}

.reader__file {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.reader__edit {
  min-width: 44px;
  min-height: 44px;
  height: 44px;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.reader__edit:hover {
  color: var(--accent);
  border-color: var(--accent);
}

.reader__edit:focus-visible,
.reader__save:focus-visible,
.reader__download:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.reader__media {
  display: flex;
  flex: 1;
  min-height: 0;
  align-items: center;
  justify-content: center;
  padding: var(--space-4);
  background: var(--paper-sunken);
  overflow: auto;
}

.reader__media img {
  display: block;
  width: auto;
  height: auto;
  max-height: 100%;
  max-width: 100%;
  object-fit: contain;
  border-radius: var(--radius-sm);
}

.reader__docx {
  display: block;
  padding: 40px;
  overflow: auto;
}

.reader__docx-pages {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-4);
}

.reader__docx-style {
  display: none;
}

.reader__docx-body :deep(.docx-wrapper) {
  background: transparent;
  padding: 0;
}

.reader__docx-body :deep(.docx-wrapper > section.docx) {
  margin: 0 auto var(--space-4);
  box-shadow: var(--shadow-1);
}

.reader__docx-body {
  max-width: 1080px;
  font-family: var(--font-serif);
  font-size: 16.5px;
  line-height: 1.9;
  letter-spacing: 0.01em;
  color: var(--ink);
}

.reader__docx-body :deep(h1),
.reader__docx-body :deep(h2),
.reader__docx-body :deep(h3) {
  font-family: var(--font-display);
  font-weight: 600;
  margin: 1.1em 0 0.5em;
  line-height: 1.25;
}

.reader__docx-body :deep(table) {
  border-collapse: collapse;
  margin: 0.8em 0;
  width: 100%;
}

.reader__docx-body :deep(td),
.reader__docx-body :deep(th) {
  border: 1px solid var(--line);
  padding: 6px 10px;
  text-align: left;
}

.reader__docx-body :deep(img) {
  max-width: 100%;
  height: auto;
}

.reader__pdf {
  /* 不能继承 .reader__media 的 flex 居中：PDF 多页总高度远超容器，
     flex 的 align-items:center 会把内容上下各裁掉一半，顶部几页永远
     滚不到（表现为"预览从第 N 页开始"）。这里改为块级正常流。 */
  display: block;
  padding: var(--space-4);
  overflow: auto;
  background: var(--paper-sunken);
  /* PDF 的多个 canvas 是逐个插入的；关闭滚动锚定，避免浏览器在内容增长时
     把视口"钉"在中间，导致预览看起来从第 N 页开始。 */
  overflow-anchor: none;
}

.reader__pdf-pages {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-3);
  overflow-anchor: none;
}

.reader__pdf-pages :deep(canvas.pdf-page) {
  max-width: 100%;
  height: auto !important;
  box-shadow: var(--shadow-1);
  background: #fff;
}

.reader__note {
  margin: 0 0 var(--space-3);
  font-size: 12px;
  color: var(--ink-soft);
}

.reader__fallback {
  padding: var(--space-5);
}

.reader__media iframe {
  width: 100%;
  height: 68vh;
  border: 0;
  border-radius: var(--radius-sm);
  background: #fff;
}

.reader__text {
  display: flex;
  flex: 1;
  min-height: 0;
  flex-direction: column;
  overflow: auto;
}

.reader__text > .reader__textarea,
.reader__text > .reader__prose,
.reader__text > .md-editor {
  flex: 1;
}

.reader__editor-loading {
  flex: 1;
  min-height: 460px;
  background: var(--paper-raised);
}

.reader__editor-error {
  display: flex;
  flex: 1;
  min-height: 460px;
  flex-direction: column;
  gap: 12px;
  align-items: center;
  justify-content: center;
  padding: 24px;
  color: var(--accent);
  font-size: var(--text-sm);
}

.reader__editor-reload {
  min-height: 44px;
  padding: 0 18px;
  border: 1px solid var(--accent);
  border-radius: var(--radius-sm);
  background: var(--accent);
  color: var(--paper-raised);
  font-size: var(--text-sm);
  font-weight: 500;
}

.reader__editor-reload:hover {
  background: var(--accent-strong);
}

.reader__editor-reload:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.reader__prose {
  width: 100%;
  max-width: 1080px;
  margin: 0;
  padding: 40px 40px 56px;
  font-family: var(--font-serif);
  font-size: 16.5px;
  line-height: 1.9;
  letter-spacing: 0.01em;
  color: var(--ink);
  white-space: pre-wrap;
  word-break: break-word;
}

.reader__markdown {
  white-space: normal;
}

.reader__markdown :deep(h1),
.reader__markdown :deep(h2),
.reader__markdown :deep(h3),
.reader__markdown :deep(h4),
.reader__markdown :deep(h5),
.reader__markdown :deep(h6) {
  margin: 1.4em 0 0.6em;
  font-family: var(--font-display);
  font-weight: 600;
  line-height: 1.25;
  letter-spacing: -0.01em;
}

.reader__markdown :deep(h1) {
  font-size: 1.7em;
}

.reader__markdown :deep(h2) {
  font-size: 1.4em;
}

.reader__markdown :deep(h3) {
  font-size: 1.18em;
}

.reader__markdown :deep(h4),
.reader__markdown :deep(h5),
.reader__markdown :deep(h6) {
  font-size: 1em;
}

.reader__markdown :deep(p) {
  margin: 0.8em 0;
}

.reader__markdown :deep(ul),
.reader__markdown :deep(ol) {
  margin: 0.8em 0;
  padding-left: 1.6em;
}

.reader__markdown :deep(li) {
  margin: 0.28em 0;
}

.reader__markdown :deep(blockquote) {
  margin: 1em 0;
  padding: 0.2em 1.1em;
  border-left: 2px solid var(--rule-strong);
  color: var(--ink-soft);
}

.reader__markdown :deep(pre) {
  margin: 1em 0;
  padding: var(--space-4);
  border: 1px solid var(--rule);
  border-radius: var(--radius-xs);
  background: var(--paper-sunken);
  overflow-x: auto;
}

.reader__markdown :deep(code) {
  padding: 0.12em 0.35em;
  border: 1px solid var(--rule);
  border-radius: var(--radius-xs);
  background: var(--paper-sunken);
  font-family: var(--font-mono);
  font-size: 0.84em;
}

.reader__markdown :deep(pre code) {
  padding: 0;
  background: transparent;
  font-size: 0.88em;
}

.reader__markdown :deep(table) {
  width: 100%;
  margin: 1em 0;
  border-collapse: collapse;
}

.reader__markdown :deep(th),
.reader__markdown :deep(td) {
  padding: 6px 10px;
  border: 1px solid var(--line);
  text-align: left;
}

.reader__markdown :deep(th) {
  background: var(--paper-sunken);
  font-weight: 600;
}

.reader__markdown :deep(a) {
  color: var(--accent);
  text-decoration: underline;
  text-underline-offset: 2px;
}

.reader__markdown :deep(img) {
  max-width: 100%;
  height: auto;
  border-radius: var(--radius-sm);
}

.reader__markdown :deep(hr) {
  margin: 1.6em 0;
  border: 0;
  border-top: 1px solid var(--line);
}

.reader__textarea {
  display: block;
  width: 100%;
  min-height: 60vh;
  padding: 32px 40px;
  border: 0;
  background: var(--paper-raised);
  font-family: var(--font-mono);
  font-size: var(--text-sm);
  line-height: 1.8;
  color: var(--ink);
  outline: none;
  resize: vertical;
}

.reader__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px var(--space-5);
  border-top: 1px solid var(--line);
  background: var(--paper-sunken);
}

.reader__count {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.reader__save {
  min-width: 44px;
  min-height: 44px;
  height: 44px;
  padding: 0 18px;
  border-radius: var(--radius-sm);
  background: var(--accent);
  color: var(--paper-raised);
  font-size: var(--text-sm);
  font-weight: 500;
}

.reader__save:hover {
  background: var(--accent-strong);
}

.reader__save:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.reader__download {
  display: inline-flex;
  min-width: 44px;
  min-height: 44px;
  height: 44px;
  align-items: center;
  padding: 0 16px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

@media (max-width: 767px) {
  .reader__docx-pages {
    align-items: stretch;
  }

  .reader__docx-body {
    max-width: 100%;
  }

  .reader__docx-body :deep(.docx-wrapper > section.docx) {
    width: 100% !important;
    min-width: 0 !important;
    max-width: 100%;
    box-sizing: border-box;
    padding: 24px 16px !important;
  }

  .reader__head {
    padding: 10px 16px;
  }

  .reader__docx,
  .reader__prose,
  .reader__textarea {
    padding: 24px 20px 36px;
  }
}

@media (max-width: 1023px) {
  .reader {
    height: auto;
    min-height: 520px;
  }
}
</style>
