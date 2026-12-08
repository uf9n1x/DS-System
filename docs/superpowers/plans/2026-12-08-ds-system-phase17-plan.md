# 阶段十七实施计划：docx 高保真预览与 Markdown 所见即所得

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development
> (recommended) or superpowers:executing-plans to implement this plan task-by-task.
> Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 docx 预览保留 Word 原排版，并把 Markdown 编辑升级为所见即所得，同时完全复用现有"保存即新版本"链路。

**Architecture:** 两个能力都是纯前端替换渲染层：docx 用 `docx-preview` 直接渲染 OOXML 到独立容器；Markdown 编辑用 `Vditor` 的 WYSIWYG 模式，输入回调接入现有 `draft` 脏标记，保存仍调用 `PUT /api/documents/<id>/content`。后端、路由、数据库、权限零改动。

**Tech Stack:** Vue 3、Vite 7、Vitest 5、Playwright、`docx-preview@0.4.1`、`vditor@4.0.1`

**Spec:** `docs/superpowers/specs/2026-12-08-phase17-docx-preview-md-editor.md`

## Global Constraints

- 只改前端：不改路由、接口、数据库、权限、上传白名单。
- 不改 `data-test` / `aria-label` / 按钮文案 / 页面标题；编辑器必须保留 `aria-label="正文"`。
- 所有颜色走 CSS 变量；组件内禁止硬编码主题色（白名单：纯白遮罩、SVG fill）。
- 常规表面禁止 `backdrop-filter`。
- 动效 160–240ms，`prefers-reduced-motion: reduce` 下关闭。
- 正文对比度 ≥ 4.5:1；焦点环 2px accent + 2px offset；点击目标 ≥ 44px。
- 前端命令在 `frontend` 目录用 `npm`；后端命令用 `.\\.venv\\Scripts\\python.exe`。
- pytest 串行，禁止 `-n` / xdist。
- 每个 Task 完成即提交，`git add <具体文件>`，禁止 `git add .`。
- 提交格式：`<type>(frontend): TaskN <简述>（pytest N passed）`。
- 断网可用：任何运行时资源不得依赖 CDN。

## 文件结构

| 文件 | 职责 |
| --- | --- |
| `frontend/src/utils/preview.js` | 保留 `isPdf` / `isDocx` / `renderPdf`；docx 改为容器渲染 |
| `frontend/src/components/DocumentReader.vue` | docx 容器 ref、Markdown 编辑态接入 Vditor |
| `frontend/src/components/MarkdownEditor.vue`（新增） | 封装 Vditor 生命周期、离线 cdn、`aria-label` |
| `frontend/scripts/copy-vditor.mjs`（新增） | 构建前把 `vditor/dist` 复制到 `public/assets/vditor` |
| `frontend/package.json` | 依赖与 `predev` / `prebuild` 脚本 |
| `frontend/tests/preview.spec.js` | docx 渲染单测替换 |
| `frontend/tests/markdown-editor.spec.js`（新增） | Vditor 封装单测（mock vditor） |
| `frontend/e2e/smoke.spec.js`、`phase13.spec.js`、`ui-regression.spec.js` | 编辑器选择器与 docx 断言更新 |

---

### Task 1: docx 高保真预览

**Files:**
- Modify: `frontend/src/utils/preview.js`
- Modify: `frontend/src/components/DocumentReader.vue`
- Modify: `frontend/tests/preview.spec.js`
- Modify: `frontend/e2e/ui-regression.spec.js:634-640`
- Modify: `frontend/package.json`（移除 `mammoth`，新增 `docx-preview`）

**Interfaces:**
- Produces: `renderDocxTo(source, container, styleContainer)` → `Promise<void>`
- Produces: `DOCX_MAX_BYTES = 20 * 1024 * 1024`
- Keeps: `isDocx(filename)`、`isPdf(filename)`、`renderPdf(blob, container)`

- [ ] **Step 1: 写失败测试（docx 渲染契约）**

把 `frontend/tests/preview.spec.js` 中 `renderDocx` 与 `sanitizeDocxHtml` 两组用例
替换为下面的内容（保留其余 `renderPdf` 用例不动）：

```js
const renderAsync = vi.fn()
vi.mock('docx-preview', () => ({
  renderAsync: (...args) => renderAsync(...args),
}))

const { DOCX_MAX_BYTES, renderDocxTo } = await import('../src/utils/preview.js')

describe('renderDocxTo', () => {
  it('超过 20MB 直接拒绝，不调用渲染器', async () => {
    const blob = { size: DOCX_MAX_BYTES + 1 }
    await expect(
      renderDocxTo(blob, document.createElement('div')),
    ).rejects.toThrow('20MB')
    expect(renderAsync).not.toHaveBeenCalled()
  })

  it('渲染到正文容器，样式写入独立样式容器', async () => {
    renderAsync.mockResolvedValue(undefined)
    const body = document.createElement('div')
    const style = document.createElement('div')

    await renderDocxTo(new Blob(['x']), body, style)

    expect(renderAsync).toHaveBeenCalledTimes(1)
    expect(renderAsync.mock.calls[0][1]).toBe(body)
    expect(renderAsync.mock.calls[0][2]).toBe(style)
  })

  it('关闭 altChunks 与批注，避免内嵌 HTML 注入', async () => {
    renderAsync.mockResolvedValue(undefined)
    await renderDocxTo(new Blob(['x']), document.createElement('div'))

    const options = renderAsync.mock.calls[0][3]
    expect(options.renderAltChunks).toBe(false)
    expect(options.renderComments).toBe(false)
    expect(options.useBase64URL).toBe(true)
  })

  it('渲染前清空容器，避免版本切换残留', async () => {
    renderAsync.mockResolvedValue(undefined)
    const body = document.createElement('div')
    body.innerHTML = '<p>旧版本</p>'

    await renderDocxTo(new Blob(['x']), body)

    expect(body.innerHTML).toBe('')
  })
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend; npx vitest run tests/preview.spec.js`
Expected: FAIL，提示 `renderDocxTo is not a function`。

- [ ] **Step 3: 实现 renderDocxTo**

在 `frontend/src/utils/preview.js` 中删除 `ALLOWED_TAGS`、`sanitizeDocxHtml`、
`renderDocx`，替换为：

```js
/** docx 预览上限：超过该体积直接提示下载 */
export const DOCX_MAX_BYTES = 20 * 1024 * 1024

/**
 * 把 docx 渲染为接近 Word 原排版的 HTML。
 *
 * 为什么用 docx-preview：mammoth 只保留语义结构，字体/字号/颜色/对齐/分页
 * 全部丢失。docx-preview 直接解析 OOXML 并按样式表渲染，视觉更接近原文件。
 *
 * @param {Blob|ArrayBuffer} source 文件内容
 * @param {HTMLElement} container 正文容器
 * @param {HTMLElement|null} styleContainer 样式容器，隔离 docx 样式避免污染全局
 * @returns {Promise<void>}
 */
export async function renderDocxTo(source, container, styleContainer = null) {
  const size = typeof source?.size === 'number' ? source.size : 0
  if (size > DOCX_MAX_BYTES) {
    throw new Error('docx 文件超过 20MB，请下载后查看')
  }
  const { renderAsync } = await import('docx-preview')
  container.innerHTML = ''
  await renderAsync(source, container, styleContainer, {
    className: 'docx',
    inWrapper: true,
    breakPages: true,
    renderHeaders: true,
    renderFooters: true,
    renderFootnotes: true,
    renderEndnotes: true,
    renderComments: false,
    renderAltChunks: false,
    useBase64URL: true,
  })
}
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend; npx vitest run tests/preview.spec.js`
Expected: PASS（docx 4 例 + pdf 原有用例）。

- [ ] **Step 5: 组件改为容器渲染**

`DocumentReader.vue` 模板中把

```html
<article class="reader__docx-body" v-html="docxHtml" />
```

改为

```html
<div class="reader__docx-body">
  <div ref="docxBody" class="reader__docx-pages" />
  <div ref="docxStyle" class="reader__docx-style" aria-hidden="true" />
</div>
```

脚本中：

- 删除 `docxHtml`、`docxMessages` 与 `renderDocx` 导入；
- 新增 `const docxBody = ref(null)`、`const docxStyle = ref(null)`；
- `renderPreview()` 的 docx 分支改为：

```js
if (isDocxPreview.value) {
  if (!docxBody.value) return
  await renderDocxTo(blob, docxBody.value, docxStyle.value)
  if (token !== renderToken) return
  return
}
```

- 版本切换/卸载时清空 `docxBody.value.innerHTML`。

样式新增（放在 `.reader__docx` 规则附近）：

```css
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
  box-shadow: 0 1px 2px rgba(28, 25, 23, 0.08);
}

@media (max-width: 767px) {
  .reader__docx-body :deep(.docx-wrapper > section.docx) {
    padding: 24px 16px !important;
  }
}
```

- [ ] **Step 6: 更新 docx E2E 断言**

`frontend/e2e/ui-regression.spec.js` 中把

```js
await expect(body.locator('h1')).toHaveText('B3 预览验证标题')
```

改为

```js
await expect(body).toContainText('B3 预览验证标题')
```

其余断言（`toContainText`、`table` 数量、`window.__pwned`、`script` 数量）保持不变。

- [ ] **Step 7: 依赖调整**

```powershell
cd frontend
npm uninstall mammoth
npm install docx-preview@0.4.1
```

- [ ] **Step 8: 跑该区域测试**

Run: `cd frontend; npm run test:unit`
Expected: 全绿（docx 用例替换后总数不变或增加）。

Run: `cd frontend; npm run build`
Expected: 构建成功。

- [ ] **Step 9: 提交**

```powershell
git add frontend/src/utils/preview.js frontend/src/components/DocumentReader.vue frontend/tests/preview.spec.js frontend/e2e/ui-regression.spec.js frontend/package.json frontend/package-lock.json
git commit -m "feat(frontend): Task1 docx 高保真预览（pytest 464 passed）"
```

---

### Task 2: Vditor 离线资源与编辑器组件

**Files:**
- Create: `frontend/scripts/copy-vditor.mjs`
- Create: `frontend/src/components/MarkdownEditor.vue`
- Create: `frontend/tests/markdown-editor.spec.js`
- Modify: `frontend/package.json`
- Modify: `.gitignore`

**Interfaces:**
- Produces: `<MarkdownEditor v-model="draft" />`，内部维护 Vditor 实例
- Produces: `MarkdownEditor.getValue()`（通过 `defineExpose`）返回最新 Markdown

**必须处理末尾换行**：Vditor 的 `getValue()` 会在文末补 `\n`，直接与
`props.modelValue` 比较会让"刚点编辑、什么都没改"被判成脏。组件内统一用
`normalizeMarkdown()` 去掉末尾空白后再比较和上抛。

- [ ] **Step 1: 写失败测试（组件契约）**

新建 `frontend/tests/markdown-editor.spec.js`：

```js
// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

const instances = []

vi.mock('vditor', () => ({
  default: class FakeVditor {
    constructor(element, options) {
      this.element = element
      this.options = options
      this.value = options.value || ''
      instances.push(this)
    }

    getValue() {
      return this.value
    }

    setValue(next) {
      this.value = next
    }

    destroy() {}
  },
}))

vi.mock('vditor/dist/index.css', () => ({}))

const MarkdownEditor = (await import('../src/components/MarkdownEditor.vue')).default

describe('MarkdownEditor', () => {
  it('用本地 cdn 初始化，避免断网白屏', () => {
    mount(MarkdownEditor, { props: { modelValue: '# 标题' } })
    expect(instances.at(-1).options.cdn).toBe('/assets/vditor')
  })

  it('使用 wysiwyg 模式并关闭本地缓存', () => {
    mount(MarkdownEditor, { props: { modelValue: '' } })
    const options = instances.at(-1).options
    expect(options.mode).toBe('wysiwyg')
    expect(options.cache.enable).toBe(false)
  })

  it('输入回调把内容同步给父组件', async () => {
    const wrapper = mount(MarkdownEditor, { props: { modelValue: '' } })
    const options = instances.at(-1).options
    options.input('# 新标题')
    await wrapper.vm.$nextTick()
    expect(wrapper.emitted('update:modelValue').at(-1)).toEqual(['# 新标题'])
  })

  it('去掉 Vditor 自动补的末尾换行，避免误判为脏', async () => {
    const wrapper = mount(MarkdownEditor, { props: { modelValue: '正文' } })
    const options = instances.at(-1).options
    options.input('正文\n')
    await wrapper.vm.$nextTick()
    expect(wrapper.emitted('update:modelValue')).toBeUndefined()
  })

  it('外部内容变化时调用 setValue 同步', async () => {
    const wrapper = mount(MarkdownEditor, { props: { modelValue: 'A' } })
    const instance = instances.at(-1)
    await wrapper.setProps({ modelValue: 'B' })
    expect(instance.value).toBe('B')
  })

  it('暴露 getValue 供保存时取最新内容', () => {
    const wrapper = mount(MarkdownEditor, { props: { modelValue: '正文' } })
    expect(wrapper.vm.getValue()).toBe('正文')
  })
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend; npx vitest run tests/markdown-editor.spec.js`
Expected: FAIL，提示找不到 `../src/components/MarkdownEditor.vue`。

- [ ] **Step 3: 写离线资源复制脚本**

新建 `frontend/scripts/copy-vditor.mjs`：

```js
/**
 * 把 vditor 的运行时资源复制到 public/assets/vditor。
 *
 * 为什么需要：Vditor 默认从 unpkg CDN 拉 lute.min.js、i18n、图标与 emoji，
 * 内网断网环境会直接白屏。复制到本地后用 cdn: '/assets/vditor' 指向静态目录。
 *
 * 为什么放在 public/assets 下：Vite 会把 public/ 内容复制到 dist/ 根目录，
 * 而后端只为 dist/assets/ 注册了静态路由；放在 public/vditor/ 会让生产环境的
 * .js 请求落到 SPA 回退，返回 index.html 导致白屏。
 */
import { cp, mkdir, rm } from 'node:fs/promises'
import { existsSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const source = resolve(root, 'node_modules/vditor/dist')
const target = resolve(root, 'public/assets/vditor/dist')

if (!existsSync(source)) {
  console.error('未找到 node_modules/vditor，请先执行 npm install')
  process.exit(1)
}

await rm(target, { recursive: true, force: true })
await mkdir(target, { recursive: true })
await cp(source, target, { recursive: true })
console.log('vditor 资源已复制到 public/assets/vditor/dist')
```

- [ ] **Step 4: 写 MarkdownEditor 组件**

新建 `frontend/src/components/MarkdownEditor.vue`：

```vue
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
    after: () => {
      const editable = host.value?.querySelector('[contenteditable="true"]')
      if (editable) editable.setAttribute('aria-label', '正文')
    },
  })
})

watch(
  () => props.modelValue,
  (next) => {
    if (!vditor) return
    if (normalizeMarkdown(next) === normalizeMarkdown(vditor.getValue())) return
    syncing = true
    vditor.setValue(next || '')
    syncing = false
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
```

- [ ] **Step 5: 运行测试确认通过**

Run: `cd frontend; npx vitest run tests/markdown-editor.spec.js`
Expected: PASS 6 例。

- [ ] **Step 6: 接依赖与构建钩子**

```powershell
cd frontend
npm install vditor@4.0.1
```

`frontend/package.json` 的 `scripts` 增加：

```json
"predev": "node scripts/copy-vditor.mjs",
"prebuild": "node scripts/copy-vditor.mjs"
```

`.gitignore` 增加：

```text
frontend/public/assets/vditor/
```

- [ ] **Step 7: 验证构建**

Run: `cd frontend; npm run build`
Expected: 构建成功，`dist/assets/vditor/dist/js/lute/lute.min.js` 存在。

- [ ] **Step 8: 提交**

```powershell
git add frontend/scripts/copy-vditor.mjs frontend/src/components/MarkdownEditor.vue frontend/tests/markdown-editor.spec.js frontend/package.json frontend/package-lock.json .gitignore
git commit -m "feat(frontend): Task2 Vditor 离线资源与编辑器组件（pytest 464 passed）"
```

---

### Task 3: 编辑链路接入与 E2E 兼容

**Files:**
- Modify: `frontend/src/components/DocumentReader.vue`
- Modify: `frontend/e2e/smoke.spec.js:200-215`
- Modify: `frontend/e2e/phase13.spec.js:66-140`

**Interfaces:**
- Consumes: `MarkdownEditor`（`v-model` + `getValue()`）
- Keeps: `requestVersionChange(versionId)` 签名与语义不变

**关键约束：Playwright 不能对 `contenteditable` 用 `fill()`**

`fill()` 只对 `<input>` / `<textarea>` 生效，对 `contenteditable` 会抛
"Element is not an <input>"。E2E 必须改成"全选 + 输入"：

```js
// 用键盘替换 contenteditable 全文：Ctrl+A 全选后直接键入
async function typeIntoEditor(editor, text) {
  await editor.click()
  await editor.press(process.platform === 'darwin' ? 'Meta+A' : 'Control+A')
  await editor.press('Backspace')
  await editor.type(text)
}
```

- [ ] **Step 1: 先改 E2E（定义新契约）**

`frontend/e2e/phase13.spec.js` 的 `openEditor` 改为：

```js
async function openEditor(page) {
  await page.goto(`/document/${state.documentId}`)
  await expect(page.locator('.timeline__item.is-current .timeline__no')).not.toHaveText('v1')
  await page.getByRole('button', { name: '编辑' }).click()
  const editor = page.locator('[data-test="md-editor"] [contenteditable="true"]')
  await expect(editor).toBeVisible()
  return editor
}
```

`toHaveValue(...)` 断言改为 `toContainText(...)`，`editor.fill(...)` 改为
`typeIntoEditor(editor, ...)`（函数见本节开头）：

```js
await expect(editor).toContainText('未保存草稿一')
```

```js
await expect(editor).toContainText('版本切换草稿')
```

`frontend/e2e/smoke.spec.js` 两处改为：

```js
await expect(
  page.locator('[data-test="md-editor"] [contenteditable="true"]'),
).toContainText(/E2E 文档正文/)
```

```js
const editor = page.locator('[data-test="md-editor"] [contenteditable="true"]')
await typeIntoEditor(editor, 'E2E 文档正文（已编辑）')
```

> `smoke.spec.js` 与 `phase13.spec.js` 各自文件顶部都要定义 `typeIntoEditor`，
> 或抽到 `frontend/e2e/helpers.js` 并在两处 import。

- [ ] **Step 2: 运行 E2E 确认失败**

Run: `cd frontend; .\node_modules\.bin\playwright.cmd test e2e/smoke.spec.js --workers=1 -g "文档"`
Expected: FAIL，找不到 `[data-test="md-editor"]`。

- [ ] **Step 3: 接入 MarkdownEditor**

`DocumentReader.vue` 模板中 `isTextPreview` 分支改为：

```html
<div v-else-if="isTextPreview" class="reader__text">
  <MarkdownEditor
    v-if="editing && isMarkdown"
    ref="mdEditor"
    v-model="draft"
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
```

脚本中：

```js
import MarkdownEditor from './MarkdownEditor.vue'

const mdEditor = ref(null)
```

`save()` 改为优先取编辑器实时内容：

```js
function save() {
  // 以编辑器实时值为准：input 回调可能因输入法组合未结束而滞后。
  // 非 Markdown（txt）没有 mdEditor，回落到 draft。
  const content = mdEditor.value?.getValue?.() ?? draft.value
  draft.value = content
  emit('update:modelValue', content)
  emit('save', content)
}
```

`cancel()` 与版本切换 watch 保持原逻辑（`draft.value = props.modelValue`）。

> 注意：`mdEditor` 只在 `editing && isMarkdown` 时渲染；txt 编辑仍是 textarea，
> `mdEditor.value` 为 `null`，`??` 会正确回落到 `draft`。不要用 `||`，
> 否则空文档会被误判为"无内容"而读不到编辑器值。

- [ ] **Step 4: 补编辑器高度样式**

`.reader__text` 增加：

```css
.reader__text {
  display: flex;
  flex: 1;
  min-height: 0;
  overflow: auto;
  flex-direction: column;
}

.reader__text > .reader__textarea,
.reader__text > .reader__prose {
  flex: 1;
}
```

- [ ] **Step 5: 跑该区域测试**

Run: `cd frontend; npm run test:unit`
Expected: 全绿。

Run: `cd frontend; .\node_modules\.bin\playwright.cmd test e2e/smoke.spec.js e2e/phase13.spec.js --workers=1`
Expected: 全绿。

- [ ] **Step 6: 提交**

```powershell
git add frontend/src/components/DocumentReader.vue frontend/e2e/smoke.spec.js frontend/e2e/phase13.spec.js
git commit -m "feat(frontend): Task3 Markdown 所见即所得接入编辑链路（pytest 464 passed）"
```

---

### Task 4: 全量验收、视觉核对与文档回写

**Files:**
- Modify: `docs/superpowers/plans/README.md`
- Modify: `README.md`（功能概览补一句预览/编辑能力）
- Modify: `docs/superpowers/specs/2026-12-08-phase17-docx-preview-md-editor.md`（回写实施结果）

- [ ] **Step 1: 后端全量回归**

Run: `.\\.venv\\Scripts\\python.exe -m pytest -q`
Expected: 464 passed（本阶段无后端改动）。

- [ ] **Step 2: 前端全量**

Run: `cd frontend; npm run test:unit`
Expected: 全绿，文件数与用例数记录到验收结论。

Run: `cd frontend; npm run test:contrast`
Expected: 通过。

Run: `cd frontend; npm run build`
Expected: 通过。

- [ ] **Step 3: E2E 全量（串行）**

```powershell
$env:DS_ADMIN_PASSWORD='管理员密码'
$env:E2E_SYSTEM_DB='ds_system_e2e'
$env:E2E_DATA_DB='ds_data_e2e'
cd frontend
.\node_modules\.bin\playwright.cmd test --workers=1
```

Expected: 51 passed / 0 skipped（用例数按实际更新记录）。

- [ ] **Step 4: 视觉核对**

在 1440 / 768 / 375 三档截图：

- docx 预览页（含表格与标题）
- Markdown 编辑态
- Markdown 只读态

保存到 `frontend/test-results/visual-phase17-*`，人工确认：

- docx 页面宽度不溢出、分页间距合理；
- 编辑态工具栏不遮挡正文；
- 375 档无横向滚动。

- [ ] **Step 4.1: 无障碍核查（Vditor 会注入大量按钮）**

Vditor 工具栏按钮自带中文 `aria-label`（如"粗体""标题"），可能与
`frontend/e2e/phase14.spec.js` 里按 `getByRole('button', { name: ... })`
的断言撞名。必须逐条核查：

```powershell
cd frontend
.\node_modules\.bin\playwright.cmd test e2e/phase14.spec.js --workers=1
```

若出现 strict mode violation（匹配到多个按钮），按下面原则处理：

- **不改**已有断言的语义与文案；
- 给新编辑器的容器加 `data-test="md-editor"`，把断言收窄到
  `page.locator('[data-test="md-editor"]')` 作用域内；
- 不删除、不改写 Vditor 的 `aria-label`。

- [ ] **Step 5: 回写文档**

- `docs/superpowers/plans/README.md` 增加阶段十七行与状态段；
- 规格文件追加「八、实施结果」：实际数字、与规格的偏差、已知取舍；
- `README.md` 功能概览补：docx 高保真预览、Markdown 所见即所得编辑。

- [ ] **Step 6: 提交**

```powershell
git add docs/superpowers/plans/README.md docs/superpowers/specs/2026-12-08-phase17-docx-preview-md-editor.md README.md
git commit -m "docs(ops): 回写阶段十七验收结果（pytest 464 passed）"
```

---

## 自检

**规格覆盖**

| 规格条目 | 对应 Task |
| --- | --- |
| docx 高保真（字体/对齐/分页/页眉页脚） | Task1 |
| docx 安全（altChunks/批注/20MB 上限） | Task1 Step3 |
| Markdown 所见即所得 | Task2 + Task3 |
| 断网可用（无 CDN） | Task2 Step3/4 |
| 保存即新版本、脏标记、版本切换确认 | Task3 |
| 只读用户不受影响 | Task3 Step3（保留只读分支） |
| 可读性/对比度/响应式 | Task4 Step2/4 |

**类型一致性**

- `renderDocxTo(source, container, styleContainer)` 在 Task1 定义并在 Task1 组件中使用；
- `MarkdownEditor` 的 `getValue()` 在 Task2 定义、Task3 消费；
- `DOCX_MAX_BYTES` 仅 Task1 使用，未跨任务泄漏命名。

**无占位符**：所有步骤均含可执行命令或完整代码。
