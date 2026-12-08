# 阶段十七实施计划：docx 高保真预览与 Markdown 所见即所得

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development
> (recommended) or superpowers:executing-plans to implement this plan task-by-task.
> Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 docx 预览保留 Word 原排版，并把 Markdown 编辑升级为所见即所得，同时完全复用现有"保存即新版本"链路。

**Architecture:** docx 用 `docx-preview` 直接渲染 OOXML 到独立容器；Markdown 编辑用 `Vditor` 的 WYSIWYG 模式，输入回调接入现有 `draft` 脏标记，保存仍调用 `PUT /api/documents/<id>/content`。

Markdown 插图需要一小块后端支持（图片落盘 + 短时效签名 URL），因为
`content_text` 只有 64KB 放不下 base64，且 `<img>` 无法携带 JWT 头。
除此之外不改路由结构、不改数据库表结构、不改权限模型。

**任务顺序**：Task1（docx）→ Task2（Vditor 组件）→ Task3（图片后端）→
Task4（编辑器插图接线）→ Task5（编辑链路接入与 E2E）→ Task6（全量验收）。

**并行建议**：Task1 与 Task3 互不依赖，可并行；Task2 与 Task3 也可并行。
Task4 必须等 Task2 + Task3 完成；Task5 等 Task4；Task6 最后跑。

**Tech Stack:** Vue 3、Vite 7、Vitest 5、Playwright、`docx-preview@0.4.1`、`vditor@4.0.1`

**Spec:** `docs/superpowers/specs/2026-12-08-phase17-docx-preview-md-editor.md`

## Global Constraints

- docx 与 Markdown 编辑只改前端；Markdown 插图新增 3 个文档图片接口，
  不改数据库表结构、不改权限模型、不改上传白名单。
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
| `backend/services/document_images.py`（新增） | 图片落盘、签名与校验 |
| `backend/routes/documents.py` | 图片上传/签名/读取三个端点 |
| `frontend/src/api/documents.js` | 图片上传与批量换签 |
| `frontend/src/utils/markdown.js` | 只读预览放行签名图片 URL |
| `frontend/src/views/DocumentView.vue` | 打开文档时批量刷新图片签名 |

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

- [x] **Step 1: 写失败测试（docx 渲染契约）**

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

- [x] **Step 2: 运行测试确认失败**

Run: `cd frontend; npx vitest run tests/preview.spec.js`
Expected: FAIL，提示 `renderDocxTo is not a function`。

- [x] **Step 3: 实现 renderDocxTo**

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

- [x] **Step 4: 运行测试确认通过**

Run: `cd frontend; npx vitest run tests/preview.spec.js`
Expected: PASS（docx 4 例 + pdf 原有用例）。

- [x] **Step 5: 组件改为容器渲染**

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

- [x] **Step 6: 更新 docx E2E 断言**

`frontend/e2e/ui-regression.spec.js` 中把

```js
await expect(body.locator('h1')).toHaveText('B3 预览验证标题')
```

改为

```js
await expect(body).toContainText('B3 预览验证标题')
```

其余断言（`toContainText`、`table` 数量、`window.__pwned`、`script` 数量）保持不变。

- [x] **Step 7: 依赖调整**

```powershell
cd frontend
npm uninstall mammoth
npm install docx-preview@0.4.1
```

- [x] **Step 8: 跑该区域测试**

Run: `cd frontend; npm run test:unit`
Expected: 全绿（docx 用例替换后总数不变或增加）。

Run: `cd frontend; npm run build`
Expected: 构建成功。

- [x] **Step 9: 提交**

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
- Produces: `<MarkdownEditor v-model="draft" :document-id="id" />`，内部维护 Vditor 实例
- Produces: `MarkdownEditor.getValue()`（通过 `defineExpose`）返回最新 Markdown

> Task2 先只做编辑器骨架与离线资源；`documentId` 与图片上传在 Task4 补齐。
> 这样 Task2 可以先跑通单测与构建，不被后端阻塞。

**必须处理末尾换行**：Vditor 的 `getValue()` 会在文末补 `\n`，直接与
`props.modelValue` 比较会让"刚点编辑、什么都没改"被判成脏。组件内统一用
`normalizeMarkdown()` 去掉末尾空白后再比较和上抛。

- [x] **Step 1: 写失败测试（组件契约）**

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

- [x] **Step 2: 运行测试确认失败**

Run: `cd frontend; npx vitest run tests/markdown-editor.spec.js`
Expected: FAIL，提示找不到 `../src/components/MarkdownEditor.vue`。

- [x] **Step 3: 写离线资源复制脚本**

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

- [x] **Step 4: 写 MarkdownEditor 组件**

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

- [x] **Step 5: 运行测试确认通过**

Run: `cd frontend; npx vitest run tests/markdown-editor.spec.js`
Expected: PASS 6 例。

- [x] **Step 6: 接依赖与构建钩子**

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

- [x] **Step 7: 验证构建**

Run: `cd frontend; npm run build`
Expected: 构建成功，`dist/assets/vditor/dist/js/lute/lute.min.js` 存在。

- [x] **Step 8: 提交**

```powershell
git add frontend/scripts/copy-vditor.mjs frontend/src/components/MarkdownEditor.vue frontend/tests/markdown-editor.spec.js frontend/package.json frontend/package-lock.json .gitignore
git commit -m "feat(frontend): Task2 Vditor 离线资源与编辑器组件（pytest 464 passed）"
```

---

### Task 3: Markdown 图片后端（落盘 + 签名 URL）

**Files:**
- Create: `backend/services/document_images.py`
- Modify: `backend/routes/documents.py`
- Create: `tests/test_document_images.py`

**Interfaces:**
- Produces: `save_document_image(user, document, stream, filename)` → `dict`
  （`{'name': str, 'size': int, 'mime': str}`）
- Produces: `sign_image_url(document_id, name, ttl=86400)` → `str`
  （`/api/documents/<id>/images/<name>?exp=<ts>&sig=<hex>`）
- Produces: `verify_image_signature(document_id, name, exp, sig)` → `bool`
- Produces: `image_path(document_id, name)` → `str`
- Produces: `list_document_images(document)` → `list[str]`

**安全不变量**

- 文件名白名单：`^[A-Za-z0-9_-]{8,64}\.(png|jpe?g|gif|webp)$`
- 扩展名白名单：`png/jpg/jpeg/gif/webp`
- 单图上限：`MAX_DOCUMENT_IMAGE_SIZE = 5 * 1024 * 1024`
- 签名：`hmac.new(SECRET_KEY, f'{document_id}:{name}:{exp}', sha256)`，
  校验用 `hmac.compare_digest`
- 校验失败统一 403，不泄露"文件是否存在"

- [x] **Step 1: 写失败测试**

新建 `tests/test_document_images.py`：

```python
"""文档图片：落盘、签名 URL 与越权访问。"""

from io import BytesIO

import pytest

from backend.errors import ApiError
from backend.services.document_images import (
    MAX_DOCUMENT_IMAGE_SIZE,
    image_path,
    list_document_images,
    save_document_image,
    sign_image_url,
    verify_image_signature,
)
from backend.services.documents import create_document
from tests.helpers import create_node


@pytest.fixture()
def document(app, db_session, make_user):
    """建一个可编辑的 md 文档。"""
    admin = make_user('img_admin', role='admin')
    parent = create_node(db_session, '图片分类')
    return create_document(
        admin, parent.id, '图文', b'# 标题', 'doc.md',
    ), admin


def test_save_document_image_writes_file_and_returns_meta(app, document):
    """图片落盘到 documents/<id>/images/，返回 name/size/mime。"""
    doc, user = document
    result = save_document_image(
        user, doc, BytesIO(b'\x89PNG\r\n\x1a\n'), 'photo.png',
    )

    assert result['size'] == 8
    assert result['mime'] == 'image/png'
    assert image_path(doc.id, result['name']).endswith(result['name'])


def test_save_document_image_rejects_non_image(app, document):
    """非图片扩展名拒绝。"""
    doc, user = document
    with pytest.raises(ApiError):
        save_document_image(user, doc, BytesIO(b'x'), 'evil.exe')


def test_save_document_image_rejects_oversize(app, document, monkeypatch):
    """超过 5MB 拒绝。"""
    doc, user = document
    monkeypatch.setattr(
        'backend.services.document_images.MAX_DOCUMENT_IMAGE_SIZE', 4,
    )
    with pytest.raises(ApiError):
        save_document_image(user, doc, BytesIO(b'12345'), 'big.png')
    assert MAX_DOCUMENT_IMAGE_SIZE == 5 * 1024 * 1024


def test_sign_and_verify_roundtrip(app, document):
    """签名可验证；篡改任一字段失败。"""
    doc, _ = document
    url = sign_image_url(doc.id, 'abc12345.png')
    assert '/api/documents/' in url and 'sig=' in url

    from urllib.parse import parse_qs, urlparse
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    exp = int(query['exp'][0])
    sig = query['sig'][0]

    assert verify_image_signature(doc.id, 'abc12345.png', exp, sig) is True
    assert verify_image_signature(doc.id + 1, 'abc12345.png', exp, sig) is False
    assert verify_image_signature(doc.id, 'other.png', exp, sig) is False


def test_verify_rejects_expired(app, document):
    """过期签名失败。"""
    doc, _ = document
    url = sign_image_url(doc.id, 'abc12345.png', ttl=-1)
    from urllib.parse import parse_qs, urlparse
    query = parse_qs(urlparse(url).query)
    assert verify_image_signature(
        doc.id, 'abc12345.png', int(query['exp'][0]), query['sig'][0],
    ) is False


def test_list_document_images_returns_names(app, document):
    """列出已上传图片名。"""
    doc, user = document
    save_document_image(user, doc, BytesIO(b'png'), 'a.png')
    save_document_image(user, doc, BytesIO(b'png'), 'b.jpg')
    names = list_document_images(doc)
    assert len(names) == 2
```

- [x] **Step 2: 运行测试确认失败**

Run: `.\\.venv\\Scripts\\python.exe -m pytest tests/test_document_images.py -q`
Expected: FAIL，`ModuleNotFoundError: backend.services.document_images`。

- [x] **Step 3: 实现服务**

新建 `backend/services/document_images.py`：

```python
"""文档内嵌图片：落盘、签名 URL 与校验。

为什么单独存储：`document_versions.content_text` 是 MySQL TEXT（64KB），
放不下 base64 图片；且 `<img>` 不会带 Authorization 头，无法直接走 JWT。
因此图片独立落盘，用短时效 HMAC 签名 URL 提供只读访问。
"""

import hashlib
import hmac
import os
import re
import time
import uuid
from urllib.parse import urlencode

from flask import current_app

from ..config import SECRET_KEY
from ..errors import ApiError
from ..extensions import db
from ..models.node import Node
from ..utils.paths import get_upload_folder
from .acl import assert_node_visible, permission_at_least

MAX_DOCUMENT_IMAGE_SIZE = 5 * 1024 * 1024
IMAGE_EXTENSIONS = {'png': 'image/png', 'jpg': 'image/jpeg',
                    'jpeg': 'image/jpeg', 'gif': 'image/gif',
                    'webp': 'image/webp'}
_NAME_RE = re.compile(r'^[A-Za-z0-9_-]{8,64}\.(png|jpe?g|gif|webp)$')


def _secret():
    """取签名密钥：优先应用配置，便于测试覆盖。"""
    try:
        return current_app.config.get('SECRET_KEY') or SECRET_KEY
    except RuntimeError:
        return SECRET_KEY


def _image_dir(document_id):
    """返回并创建图片目录。"""
    path = os.path.join(
        get_upload_folder(), 'documents', str(document_id), 'images',
    )
    os.makedirs(path, exist_ok=True)
    return path


def image_path(document_id, name):
    """
    返回图片绝对路径，并校验文件名合法。

    Raises:
        ApiError: 文件名不符合白名单（防路径穿越）。
    """
    if not _NAME_RE.match(name or ''):
        raise ApiError('图片名不合法', 400)
    return os.path.join(_image_dir(document_id), name)


def save_document_image(user, document, stream, filename):
    """
    保存一张文档图片。

    Args:
        user: 操作人。
        document: Document 对象。
        stream: 文件对象或字节。
        filename: 原始文件名，仅用于取扩展名。

    Returns:
        dict: {'name', 'size', 'mime'}
    """
    node = db.session.get(Node, document.node_id)
    permission = assert_node_visible(
        user, node, 'view', missing_message='文档不存在',
    )
    if not permission_at_least(permission, 'edit'):
        raise ApiError('没有编辑该文档的权限', 403)

    extension = (filename or '').rsplit('.', 1)[-1].lower()
    if extension not in IMAGE_EXTENSIONS:
        raise ApiError('只允许 png/jpg/jpeg/gif/webp 图片', 400)
    data = stream.read() if hasattr(stream, 'read') else stream
    if not data:
        raise ApiError('图片内容为空', 400)
    if len(data) > MAX_DOCUMENT_IMAGE_SIZE:
        raise ApiError('单张图片不能超过 5MB', 413)

    name = f'{uuid.uuid4().hex}.{extension}'
    with open(image_path(document.id, name), 'wb') as handle:
        handle.write(data)
    return {
        'name': name,
        'size': len(data),
        'mime': IMAGE_EXTENSIONS[extension],
    }


def _signature(document_id, name, exp):
    """计算 HMAC-SHA256 签名。"""
    message = f'{document_id}:{name}:{exp}'.encode('utf-8')
    return hmac.new(_secret().encode('utf-8'), message, hashlib.sha256).hexdigest()


def sign_image_url(document_id, name, ttl=86400):
    """
    生成短时效签名 URL。

    Args:
        document_id: 文档 ID。
        name: 图片文件名。
        ttl: 有效期秒数，负数用于测试过期。

    Returns:
        str: 可直接放进 <img src> 的相对 URL。
    """
    exp = int(time.time()) + int(ttl)
    query = urlencode({'exp': exp, 'sig': _signature(document_id, name, exp)})
    return f'/api/documents/{document_id}/images/{name}?{query}'


def verify_image_signature(document_id, name, exp, sig):
    """
    校验签名与有效期。

    Returns:
        bool: 通过为 True。
    """
    if not sig or not exp:
        return False
    try:
        exp_value = int(exp)
    except (TypeError, ValueError):
        return False
    if exp_value < int(time.time()):
        return False
    expected = _signature(document_id, name, exp_value)
    return hmac.compare_digest(expected, str(sig))


def list_document_images(document):
    """
    列出文档已上传的图片文件名。

    Returns:
        list[str]: 文件名列表，按名称排序。
    """
    folder = _image_dir(document.id)
    return sorted(
        name for name in os.listdir(folder)
        if _NAME_RE.match(name)
    )
```

- [x] **Step 4: 运行服务测试确认通过**

Run: `.\\.venv\\Scripts\\python.exe -m pytest tests/test_document_images.py -q`
Expected: PASS 7 例。

- [x] **Step 5: 加三个端点**

在 `backend/routes/documents.py` 追加（放在 `save_content` 之后）：

> 说明：该文件已导入 `os`、`send_file`、`jsonify`、`request`、
> `jwt_required`、`record_audit`、`get_current_user`，无需重复导入。

```python
@bp.route('/<int:document_id>/images', methods=['POST'], strict_slashes=False)
@jwt_required()
def upload_document_image(document_id):
    """上传 Markdown 内嵌图片，返回签名 URL。"""
    user = get_current_user()
    document = get_document(document_id, user, 'edit')
    upload, filename = _read_upload()
    saved = save_document_image(user, document, upload, filename)
    record_audit(
        'document.image.upload',
        target_type='document',
        target_id=document.id,
        target_name=document.node.name,
        detail={'name': saved['name'], 'size': saved['size']},
        user=user,
    )
    db.session.commit()
    return jsonify({
        'image': {
            **saved,
            'url': sign_image_url(document.id, saved['name']),
        },
    }), 201


@bp.route('/<int:document_id>/images/sign', methods=['POST'], strict_slashes=False)
@jwt_required()
def resign_document_images(document_id):
    """为文档已有图片批量换发签名 URL。"""
    user = get_current_user()
    document = get_document(document_id, user, 'view')
    return jsonify({
        'images': [
            {'name': name, 'url': sign_image_url(document.id, name)}
            for name in list_document_images(document)
        ],
    }), 200


@bp.route('/<int:document_id>/images/<name>', methods=['GET'], strict_slashes=False)
def read_document_image(document_id, name):
    """按签名读取图片；不校验 JWT，只校验签名与有效期。"""
    exp = request.args.get('exp', type=int)
    sig = request.args.get('sig', '')
    if not verify_image_signature(document_id, name, exp, sig):
        raise ApiError('图片链接无效或已过期', 403)
    path = image_path(document_id, name)
    if not os.path.exists(path):
        raise ApiError('图片不存在', 404)
    return send_file(path, mimetype=_IMAGE_MIME.get(
        name.rsplit('.', 1)[-1].lower(), 'application/octet-stream',
    ))
```

并在文件顶部补导入：

```python
from ..services.document_images import (
    IMAGE_EXTENSIONS as _IMAGE_MIME,
    image_path,
    list_document_images,
    save_document_image,
    sign_image_url,
    verify_image_signature,
)
```

- [x] **Step 6: 补接口测试**

在 `tests/test_documents_api.py` 追加：

```python
def test_upload_image_and_read_with_signature(client, login, make_user):
    """上传图片返回签名 URL，签名可读、篡改 403。"""
    admin = make_user('imgapi', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])

    uploaded = client.post(
        f"/api/documents/{document['id']}/images",
        data={'file': (BytesIO(b'\x89PNG\r\n\x1a\n'), 'p.png')},
        headers=headers, content_type='multipart/form-data',
    )
    assert uploaded.status_code == 201
    url = uploaded.get_json()['image']['url']

    ok = client.get(url)
    assert ok.status_code == 200
    assert ok.mimetype == 'image/png'

    broken = client.get(url.replace('sig=', 'sig=0'))
    assert broken.status_code == 403


def test_resign_returns_urls_for_existing_images(client, login, make_user):
    """批量换签返回所有图片。"""
    admin = make_user('imgapi2', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])
    client.post(
        f"/api/documents/{document['id']}/images",
        data={'file': (BytesIO(b'png'), 'a.png')},
        headers=headers, content_type='multipart/form-data',
    )

    resigned = client.post(
        f"/api/documents/{document['id']}/images/sign", headers=headers,
    )
    assert resigned.status_code == 200
    images = resigned.get_json()['images']
    assert len(images) == 1
    assert images[0]['url'].startswith('/api/documents/')


def test_read_image_requires_valid_signature_not_jwt(client, login, make_user):
    """图片读取只校验签名：无 JWT 可读，签名错误 403。"""
    admin = make_user('imgapi3', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])
    uploaded = client.post(
        f"/api/documents/{document['id']}/images",
        data={'file': (BytesIO(b'png'), 'a.png')},
        headers=headers, content_type='multipart/form-data',
    )
    url = uploaded.get_json()['image']['url']

    # 不带任何 Authorization 头也能读（<img> 的真实行为）
    assert client.get(url).status_code == 200
    assert client.get(f"{url.split('?')[0]}?exp=1&sig=bad").status_code == 403
    assert client.get(url.split('?')[0]).status_code == 403
```

- [x] **Step 7: 跑后端测试**

Run: `.\\.venv\\Scripts\\python.exe -m pytest tests/test_document_images.py tests/test_documents_api.py tests/test_documents.py -q`
Expected: 全绿。

- [x] **Step 8: 提交**

```powershell
git add backend/services/document_images.py backend/routes/documents.py tests/test_document_images.py tests/test_documents_api.py
git commit -m "feat(doc): Task3 Markdown 图片存储与签名 URL（pytest N passed）"
```

---

### Task 4: 编辑器插图接线

**Files:**
- Modify: `frontend/src/api/documents.js`
- Modify: `frontend/src/components/MarkdownEditor.vue`
- Modify: `frontend/src/utils/markdown.js`
- Modify: `frontend/src/views/DocumentView.vue`
- Modify: `frontend/tests/markdown-editor.spec.js`
- Modify: `frontend/tests/phase14-task7.spec.js`（如受影响）

**Interfaces:**
- Consumes: `POST /api/documents/<id>/images` → `{image:{name,size,mime,url}}`
- Consumes: `POST /api/documents/<id>/images/sign` → `{images:[{name,url}]}`
- Produces: `<MarkdownEditor :document-id="id" />`，上传走自定义 `handler`

- [ ] **Step 1: 补 API 封装**

`frontend/src/api/documents.js` 追加：

```js
  // 上传 Markdown 内嵌图片，返回签名 URL
  uploadImage: (id, file) => {
    const form = new FormData()
    form.append('file', file)
    return client.post(`/documents/${id}/images`, form)
  },
  // 为已有图片批量换发签名 URL
  resignImages: (id) => client.post(`/documents/${id}/images/sign`),
```

- [ ] **Step 2: 写失败测试（上传回调）**

在 `frontend/tests/markdown-editor.spec.js` 追加：

```js
const uploadImage = vi.fn()
vi.mock('../src/api/documents', () => ({
  documentsApi: {
    uploadImage: (...args) => uploadImage(...args),
    resignImages: vi.fn(),
  },
}))

it('图片上传成功后返回可直接插入的 URL', async () => {
  uploadImage.mockResolvedValue({
    data: { image: { url: '/api/documents/1/images/a.png?exp=1&sig=x' } },
  })
  mount(MarkdownEditor, { props: { modelValue: '', documentId: '1' } })
  const handler = instances.at(-1).options.upload.handler

  const result = await handler([new File(['x'], 'a.png', { type: 'image/png' })])

  expect(uploadImage).toHaveBeenCalledWith('1', expect.any(File))
  expect(result).toContain('/api/documents/1/images/a.png')
})

it('图片上传失败时返回错误文案而不是抛出', async () => {
  uploadImage.mockRejectedValue({
    response: { data: { error: '单张图片不能超过 5MB' } },
  })
  mount(MarkdownEditor, { props: { modelValue: '', documentId: '1' } })
  const handler = instances.at(-1).options.upload.handler

  const result = await handler([new File(['x'], 'big.png', { type: 'image/png' })])

  expect(result).toBe('单张图片不能超过 5MB')
})
```

- [ ] **Step 3: 运行测试确认失败**

Run: `cd frontend; npx vitest run tests/markdown-editor.spec.js`
Expected: FAIL，`options.upload` 为 undefined。

- [ ] **Step 4: 组件加上传配置**

`MarkdownEditor.vue` 在 Task2 已声明 `documentId` prop，这里补上传配置：

```js
    upload: {
      accept: 'image/png,image/jpeg,image/gif,image/webp',
      max: 5 * 1024 * 1024,
      multiple: false,
      handler: async (files) => {
        const file = files?.[0]
        if (!file) return '未选择图片'
        try {
          const { data } = await documentsApi.uploadImage(props.documentId, file)
          return data.image.url
        } catch (error) {
          return errorMessage(error, '图片上传失败')
        }
      },
    },
```

`toolbar` 里补上 `'upload'`（Task2 为避免后端未就绪时点上传报错，
先没放；Task4 后端已完成后加回）。

- [ ] **Step 5: 让只读预览也放行签名图片**

`frontend/src/utils/markdown.js` 的 `isRenderableImageSource` 改为：

```js
function isRenderableImageSource(src) {
  const value = (src || '').trim()
  return /^https?:\/\//i.test(value)
    || /^data:image\//i.test(value)
    // 文档内嵌图片：/api/documents/<id>/images/<name>?exp=&sig=
    || /^\/api\/documents\/\d+\/images\/[A-Za-z0-9_-]+\.(png|jpe?g|gif|webp)\?/.test(value)
}
```

并在 `phase14-task7.spec.js` 补一条：签名图片 URL 不被替换成占位文本。

```js
it('签名图片 URL 正常渲染为 img', () => {
  const html = renderMarkdown(
    '![图](/api/documents/1/images/abc12345.png?exp=1&sig=x)',
  )
  expect(html).toContain('<img')
  expect(html).not.toContain('相对路径图片')
})
```

- [ ] **Step 6: 打开文档时刷新签名**

`DocumentView.vue` 的 `load()` 里 `store.load()` 之后调用 `refreshImageSignatures()`
（只对 md/txt 且可编辑的文档执行；历史版本预览不换签）：

```js
async function load() {
  try {
    await store.load(props.documentId)
    await refreshPreview()
    await refreshImageSignatures()
  } catch (error) {
    ui.toast(errorMessage(error, '加载文档失败'), 'error')
  }
}
```

```js
// 签名 URL 24h 过期：进入文档时批量换签，保证旧正文里的图片仍能显示
async function refreshImageSignatures() {
  if (!store.document?.can_edit_text) return
  // 只处理当前版本；浏览历史版本时正文只读，不换签
  if (store.selectedVersionId !== store.document?.current_version?.id) return
  try {
    const { data } = await documentsApi.resignImages(props.documentId)
    const map = new Map(data.images.map((item) => [item.name, item.url]))
    let content = store.content || ''
    let changed = false
    content = content.replace(
      /\/api\/documents\/\d+\/images\/([A-Za-z0-9_-]+\.(?:png|jpe?g|gif|webp))\?[^)\s]*/g,
      (full, name) => {
        const next = map.get(name)
        if (next && next !== full) {
          changed = true
          return next
        }
        return full
      },
    )
    if (changed) store.content = content
  } catch (error) {
    // 换签失败不阻断阅读，图片可能显示为破图
  }
}
```

> 这一步只改前端展示用的 `store.content`，**不自动保存**；
> 用户点保存时才写入新版本，避免"只是打开文档就产生新版本"。

- [ ] **Step 7: 跑测试**

Run: `cd frontend; npm run test:unit`
Expected: 全绿。

Run: `cd frontend; npm run build`
Expected: 通过。

- [ ] **Step 8: 提交**

```powershell
git add frontend/src/api/documents.js frontend/src/components/MarkdownEditor.vue frontend/src/utils/markdown.js frontend/src/views/DocumentView.vue frontend/tests/markdown-editor.spec.js frontend/tests/phase14-task7.spec.js
git commit -m "feat(frontend): Task4 Markdown 编辑器插图与签名刷新（pytest N passed）"
```

---

### Task 5: 编辑链路接入与 E2E 兼容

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
git commit -m "feat(frontend): Task5 Markdown 所见即所得接入编辑链路（pytest N passed）"
```

---

### Task 6: 全量验收、视觉核对与文档回写

**Files:**
- Modify: `docs/superpowers/plans/README.md`
- Modify: `README.md`（功能概览补一句预览/编辑能力）
- Modify: `docs/superpowers/specs/2026-12-08-phase17-docx-preview-md-editor.md`（回写实施结果）
- Modify: `frontend/e2e/ui-regression.spec.js`（新增插图 E2E）

- [ ] **Step 1: 后端全量回归**

Run: `.\\.venv\\Scripts\\python.exe -m pytest -q`
Expected: 464 + 新增图片用例（约 471 passed），以实际数字回写。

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

- [ ] **Step 3.1: 新增插图 E2E**

在 `frontend/e2e/ui-regression.spec.js` 追加一条端到端用例：

```js
test('Markdown 编辑器可插入图片并在保存后仍显示', async ({ page, request }) => {
  // 1. 用接口建一个 md 文档
  const admin = await request.post('/api/auth/login', {
    data: { username: 'admin', password: ADMIN_PASSWORD },
  })
  const headers = { Authorization: `Bearer ${(await admin.json()).access_token}` }
  const suffix = Date.now().toString(36)
  const parent = await request.post('/api/nodes', {
    headers,
    data: { parent_id: null, node_type: 'category', name: `E2E图片根-${suffix}` },
  })
  const parentId = (await parent.json()).node.id
  const created = await request.post('/api/documents', {
    headers,
    multipart: {
      parent_id: String(parentId),
      title: `E2E图片文档-${suffix}`,
      file: { name: 'img.md', mimeType: 'text/markdown', buffer: Buffer.from('# 图\n') },
    },
  })
  const documentId = (await created.json()).document.id

  // 2. 上传图片拿签名 URL
  const png = Buffer.from(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
    'base64',
  )
  const uploaded = await request.post(`/api/documents/${documentId}/images`, {
    headers,
    multipart: {
      file: { name: 'dot.png', mimeType: 'image/png', buffer: png },
    },
  })
  expect(uploaded.ok()).toBeTruthy()
  const imageUrl = (await uploaded.json()).image.url

  // 3. 把图片写进正文并保存
  await request.put(`/api/documents/${documentId}/content`, {
    headers,
    data: { content: `# 图\n\n![点](${imageUrl})\n` },
  })

  // 4. 打开页面，确认图片真实加载（naturalWidth > 0）
  await login(page, 'admin', ADMIN_PASSWORD)
  await page.goto(`/document/${documentId}`)
  const image = page.locator('.reader__markdown img').first()
  await expect(image).toBeVisible()
  expect(await image.evaluate((node) => node.naturalWidth)).toBeGreaterThan(0)
})
```

- [ ] **Step 4: 视觉核对**

在 1440 / 768 / 375 三档截图：

- docx 预览页（含表格与标题）
- Markdown 编辑态
- Markdown 只读态
- Markdown 含图片的只读态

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
- `README.md` 功能概览补：docx 高保真预览、Markdown 所见即所得编辑、Markdown 插图。
- `deploy/docker/README.md` 与 `deploy/linux.md` 的「目录」说明补一句：
  文档图片存放在 `uploads/documents/<id>/images/`，随上传目录一起备份。

- [ ] **Step 6: 提交**

```powershell
git add docs/superpowers/plans/README.md docs/superpowers/specs/2026-12-08-phase17-docx-preview-md-editor.md README.md deploy/docker/README.md deploy/linux.md
git commit -m "docs(ops): 回写阶段十七验收结果（pytest N passed）"
```

---

## 自检

**规格覆盖**

| 规格条目 | 对应 Task |
| --- | --- |
| docx 高保真（字体/对齐/分页/页眉页脚） | Task1 |
| docx 安全（altChunks/批注/20MB 上限） | Task1 Step3 |
| Markdown 所见即所得 | Task2 + Task5 |
| 断网可用（无 CDN） | Task2 Step3/4 |
| Markdown 插图（上传/鉴权/离线） | Task3 + Task4 |
| 图片签名过期自动刷新 | Task4 Step6 |
| 保存即新版本、脏标记、版本切换确认 | Task5 |
| 只读用户不受影响 | Task5 Step3（保留只读分支） |
| 可读性/对比度/响应式 | Task6 Step2/4 |

**类型一致性**

- `renderDocxTo(source, container, styleContainer)` 在 Task1 定义并在 Task1 组件中使用；
- `MarkdownEditor` 的 `getValue()` 在 Task2 定义、Task5 消费；
- `save_document_image` / `sign_image_url` / `verify_image_signature` 在 Task3 定义，
  Task3 的路由与 Task4 的前端共用同一套 URL 约定
  （`/api/documents/<id>/images/<name>?exp=&sig=`）；
- `DOCX_MAX_BYTES`、`MAX_DOCUMENT_IMAGE_SIZE` 各自独立，未跨任务混用。

**无占位符**：所有步骤均含可执行命令或完整代码。
