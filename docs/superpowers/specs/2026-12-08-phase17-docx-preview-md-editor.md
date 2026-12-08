# 阶段十七规格：docx 高保真预览与 Markdown 所见即所得编辑

- 日期：2026-12-08
- 状态：待评审
- 前置：阶段十六完成，tag `v0.16-phase16`；基线 pytest 464 / Vitest 86 / E2E 51
- 范围：**纯前端**。不改路由、接口、数据库、权限、上传白名单

## 一、背景

当前 docx 预览走 `mammoth.convertToHtml()`，只保留语义结构（标题/列表/表格/图片），
字体、字号、颜色、对齐、缩进、分页、页眉页脚全部丢失，视觉上像"重新排版"。
用户反馈"看起来没有格式"，但业务上并不需要在线编辑 Office 文件。

Markdown 目前用 `<textarea>` 编辑，编辑态看不到排版效果，与"所见即所得"的预期不符。

## 二、目标

1. docx 预览接近 Word 原貌：保留字体、字号、颜色、加粗斜体、对齐、缩进、
   表格边框、图片、分页、页眉页脚、脚注。
2. Markdown 编辑改为所见即所得（WYSIWYG），中文输入法与排版友好。
3. **不改变**业务流程：预览 → 下载 → 本地编辑 → 上传新版本；正文保存仍生成新版本。
4. 断网环境可用：不依赖任何 CDN。

## 三、非目标（明确不做）

| 项 | 原因 |
| --- | --- |
| Office 在线编辑（ONLYOFFICE / Collabora） | 需独立服务 + WOPI/签名鉴权，超出"预览-下载-上传"流程 |
| 服务端 LibreOffice 转 PDF | 需新增 700MB 级依赖与转换队列，本阶段用纯前端方案即可满足 |
| PDF 正文编辑 | 任何方案都只能注释/表单，不能改正文 |
| xlsx 在线预览 | 当前 xlsx 为下载型；如后续需要另立阶段 |
| doc（旧二进制）、pptx | 上传白名单本身不含 `.doc`；pptx 为下载型 |
| 多人实时协同 | 无协同后端，YAGNI |

## 四、方案

### 4.1 docx：`docx-preview`

- 库：`docx-preview@0.4.1`（Apache-2.0），约 75KB min，依赖 `jszip`
- 直接解析 OOXML，按 Word 样式表渲染为"纸张页面"HTML
- 渲染到独立容器，样式写入独立 `styleContainer`，避免污染全局
- 安全选项：
  - `renderAltChunks: false`：禁止 docx 内嵌 HTML 片段注入
  - `renderComments: false`：不渲染批注
  - `useBase64URL: true`：图片内联为 data URL，避免 blob 泄漏
- 体积上限：超过 `DOCX_MAX_BYTES = 20MB` 直接提示下载
- 失败降级：渲染异常时展示"无法预览该文档，请下载后查看"+ 下载按钮

### 4.2 Markdown：`Vditor@4.0.1`

- 库：`vditor@4.0.1`（MIT），国产、默认 `zh_CN`、中文输入法与表格体验好
- 模式：`mode: 'wysiwyg'`
- **离线资源本地化**：Vditor 默认从 `https://unpkg.com/vditor@4.0.1` 拉
  `lute.min.js`、i18n、图标、emoji、内容主题；断网会白屏。必须：
  1. 构建前把 `node_modules/vditor/dist` 复制到 `frontend/public/assets/vditor/dist`
  2. 初始化时设置 `cdn: '/assets/vditor'`

  **为什么放在 `/assets` 下**：Vite 会把 `public/` 内容复制到 `dist/` 根目录，
  但后端只为 `dist/assets/` 注册了静态路由（`backend/app.py` 的
  `frontend_assets`），其余路径会落到 SPA 回退并返回 `index.html`。
  若放在 `public/vditor/`，生产环境请求 `.js` 会拿到 HTML 而白屏。
  放在 `public/assets/vditor/` 可复用现有路由，**无需改动后端**。
- 关闭本地缓存：`cache: { enable: false }`，避免与版本机制冲突
- 只读预览仍走现有 `markdown-it + DOMPurify`（`.reader__markdown`），不改

### 4.3 编辑链路兼容

| 现有机制 | 兼容方式 |
| --- | --- |
| `draft` 脏标记 | Vditor `input` 回调 → `emit('update:modelValue')` → 现有 `watch(draft)` 判定 |
| `requestVersionChange` | 不改；仍按 `editing && dirty` 弹确认 |
| 保存 | `save()` 前用 `vditor.getValue()` 取最新 Markdown，再 `emit('save')` |
| 生成新版本 | 走现有 `PUT /api/documents/<id>/content`，后端零改动 |
| 只读用户 | 不渲染编辑器，保持现有渲染预览 |

## 五、验收标准

1. docx 预览保留字体/字号/颜色/对齐/表格/图片/分页，页面级视觉接近 Word；
2. docx 内嵌 HTML 片段与脚本不执行（`window.__pwned` 为 `undefined`）；
3. 超过 20MB 的 docx 不进入渲染，直接提示下载；
4. Markdown 编辑态为所见即所得，`# ` 输入即时变标题；
5. 断网（禁用外网）下 Vditor 可正常初始化并编辑；
6. 编辑 → 保存生成新版本，版本号递增，内容可回读；
7. 编辑中切换版本/离开页面仍弹"未保存的修改"确认；
8. 只读用户看不到编辑按钮，Markdown 仍按现有方式渲染；
9. 正文对比度 ≥ 4.5:1，焦点环 2px accent + 2px offset，点击目标 ≥ 44px；
10. `npm run build` 通过，pytest 不回归，Vitest/E2E 全绿。

## 六、风险与取舍

| 风险 | 说明 | 处置 |
| --- | --- | --- |
| 包体积增加 | Vditor 的 `lute.min.js` 约 3.7MB（Markdown 引擎） | 仅编辑态按需动态加载，首屏不加载 |
| docx 保真度上限 | HTML 无法 100% 还原 Word（文本框、艺术字、复杂环绕） | 文档中说明；关键内容仍可下载查看 |
| 编辑器 DOM 变化 | E2E 依赖 `textarea[aria-label="正文"]` | 保留 `aria-label="正文"`，用例改为 contenteditable 选择器 |
| docx-preview 不产出 `<h1>` | 标题以带样式的 `<p>` 渲染 | E2E 改为断言文本与表格数量 |

## 七、回滚

纯前端改动，`git revert` 对应提交即可；无数据迁移、无接口变更。
