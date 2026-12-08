# 阶段十七规格：docx 高保真预览与 Markdown 所见即所得编辑

- 日期：2026-12-08
- 状态：已实施并验收（2026-12-08）
- 前置：阶段十六完成，tag `v0.16-phase16`；基线 pytest 464 / Vitest 86 / E2E 51
- 范围：**以前端为主**。docx 预览与 Markdown 编辑是纯前端；
  Markdown 插图需要新增 3 个文档图片接口与独立图片存储，
  **不改数据库表结构、不改权限模型、不改上传白名单**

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
5. Markdown 编辑器支持**插入图片**：图片存后端、按文档权限鉴权、离线可用。

## 三、非目标（明确不做）

| 项 | 原因 |
| --- | --- |
| Office 在线编辑（ONLYOFFICE / Collabora） | 需独立服务 + WOPI/签名鉴权，超出"预览-下载-上传"流程 |
| 服务端 LibreOffice 转 PDF | 需新增 700MB 级依赖与转换队列，本阶段用纯前端方案即可满足 |
| PDF 正文编辑 | 任何方案都只能注释/表单，不能改正文 |
| xlsx 在线预览 | 当前 xlsx 为下载型；如后续需要另立阶段 |
| doc（旧二进制）、pptx | 上传白名单本身不含 `.doc`；pptx 为下载型 |
| 多人实时协同 | 无协同后端，YAGNI |
| 图片内嵌 base64 进正文 | `document_versions.content_text` 是 TEXT（64KB），放图会撑爆且拖慢全文检索 |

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
| 生成新版本 | 走现有 `PUT /api/documents/<id>/content`，该接口零改动 |
| 只读用户 | 不渲染编辑器，保持现有渲染预览 |

### 4.4 Markdown 插图（新增）

**为什么不能内嵌 base64**：`content_text` 列是 MySQL `TEXT`，上限 64KB；
一张手机照片就有 2–5MB。必须把图片作为独立文件存储。

**为什么不能直接用 `<img src="/api/...">`**：浏览器加载 `<img>` 不会带
`Authorization` 头，而现有文档预览接口是 `@jwt_required()`，会 401。

**方案**：短时效签名 URL。

1. 上传：`POST /api/documents/<id>/images`（multipart），要求 `edit` 权限；
   图片落盘到 `uploads/documents/<id>/images/<uuid>.<ext>`；
   返回 `{ "url": "/api/documents/<id>/images/<name>?exp=...&sig=..." }`。
2. 访问：`GET /api/documents/<id>/images/<name>` 不需要 JWT，
   改为校验 `exp` 与 `sig`（HMAC-SHA256，密钥复用 `SECRET_KEY`，
   绑定 `document_id + name + exp`）。
3. Markdown 里只存这个短 URL；签名过期后图片无法加载，但正文仍可读。
4. 只读预览的 `markdown-it` 渲染也要放行该 URL（现有
   `isRenderableImageSource` 只允许 `http(s)` 与 `data:`，需要补相对路径规则）。

**安全约束**：

- 只允许 `png/jpg/jpeg/gif/webp`，单图 ≤ 5MB；
- 文件名只接受 `[A-Za-z0-9_-]+\.(png|jpe?g|gif|webp)`，拒绝路径穿越；
- 签名 URL 有效期 24 小时，过期需重新进入编辑态获取；
- 签名校验用 `hmac.compare_digest`，避免时序攻击；
- 上传仍记审计 `document.image.upload`。

**取舍**：签名 URL 会让"导出 Markdown 到站外"时图片失效——这是有意的，
因为图片属于受权限保护的资料，不应随文本外流。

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
11. Markdown 编辑器可插入图片，插入后立即显示，保存后重新打开仍能显示；
12. 无权限用户直接访问图片 URL（无签名或签名错误）返回 403。

## 六、风险与取舍

| 风险 | 说明 | 处置 |
| --- | --- | --- |
| 包体积增加 | Vditor 的 `lute.min.js` 约 3.7MB（Markdown 引擎） | 仅编辑态按需动态加载，首屏不加载 |
| docx 保真度上限 | HTML 无法 100% 还原 Word（文本框、艺术字、复杂环绕） | 文档中说明；关键内容仍可下载查看 |
| 编辑器 DOM 变化 | E2E 依赖 `textarea[aria-label="正文"]` | 保留 `aria-label="正文"`，用例改为 contenteditable 选择器 |
| docx-preview 不产出 `<h1>` | 标题以带样式的 `<p>` 渲染 | E2E 改为断言文本与表格数量 |
| 签名 URL 24h 过期 | 旧文档里的图片过期后不显示 | 打开文档时调 `POST /api/documents/<id>/images/sign` 批量换新签名，前端替换正文里的 URL |

## 七、回滚

代码回退即可（`git revert` 对应提交）：无数据库迁移、无表结构变更。
新增的 3 个图片接口随代码回退一并消失；已上传的图片文件留在
`uploads/documents/<id>/images/`，不影响正文与版本，可手工清理。

## 八、实施结果

- 验收日期：2026-12-08
- 结论：**通过**，建议打 `v0.17-phase17` 里程碑 tag

### 8.1 实际数字

| 项目 | 结果 |
| --- | --- |
| 后端 pytest | **484 passed**（串行，0 failed） |
| 前端 Vitest | **128 passed / 24 files** |
| E2E 全量 | **54 passed / 0 skipped**（`--workers=1`） |
| 对比度 | `npm run test:contrast` 通过；正文 15.39:1、次级 6.97:1、徽章 7.47:1 |
| 构建 | `npm run build` 通过 |
| 入口体积 | JS **424.53 kB** / CSS **593.11 kB** |
| 按需 chunk | `MarkdownEditor` 300.55 kB、`docx-preview` 173.38 kB |
| uploads | 测试侧无新增残留；验收期间用户并发手工上传使 1750 → 1756 |
| 业务库只读 | users **5** / nodes **13 → 14（用户手工新增）** / table_meta **3** |

视觉核对覆盖 1440×900、768×1024、375×812 三档，共 12 张主截图
（docx、Markdown 只读、Markdown 插图只读、Markdown 编辑态），另附三张
docx 第二页截图。所有状态 `document.documentElement.scrollWidth` 均不超过
`clientWidth + 1`；编辑态工具栏底边与正文顶边相接（1440/768/375 分别为
275/322/428 px），无遮挡。375 档发现 docx 页面因 flex 居中导致左侧裁切，
已在 `DocumentReader.vue` 的 767px 断点将页面宽度收窄到容器内，桌面纸张宽度不变。

### 8.2 与规格的偏差

1. **docx 标题不是 `<h1>`**：`docx-preview` 以带样式的 `<p>` 渲染标题，
   E2E 改为断言文本与表格数量，不依赖标题标签。
2. **编辑器按需 chunk**：`MarkdownEditor` 通过 `defineAsyncComponent` 动态加载，
   Vditor 的 JS/CSS 不进入首屏；首屏入口 JS 维持 424.15 kB。
3. **签名 URL 过期需换签**：签名有效期 24 小时；打开文档时调用
   `POST /api/documents/<id>/images/sign` 批量换发，旧正文 URL 在展示层替换，
   不写回版本内容。历史版本只读，不做换签。
4. **E2E fixture 变化**：Vditor 是 `contenteditable`，不能使用 `fill()`；
   既有用例改用 `typeIntoEditor()`（全选 + Backspace + 输入），
   编辑区仍保留 `aria-label="正文"`。Vditor 运行时会存在两个
   `contenteditable` 节点，新断言只在 `[data-test="md-editor"]` 作用域内定位。
5. **移动端 docx 重排**：小于 768px 时 docx 页面宽度改为 100%，
   表格单元格按容器换行；这是为消除左侧裁切做的显示层适配，不改变 docx 文件本身。

### 8.3 已知取舍

- docx 无法 100% 还原 Word 的文本框、艺术字与复杂环绕；关键内容仍以下载原文件为准。
- 图片独立存储解决了 `content_text` 64KB 上限，但导出 Markdown 到站外时签名图片会失效，
  这是有意的权限边界。
- 签名 URL 过期后正文仍可读、图片显示占位；重新进入文档即可换签，不生成新版本。
- Vditor 的 `lute.min.js` 体积较大，因此只允许编辑态按需加载；只读预览继续使用
  `markdown-it + DOMPurify`。

### 8.4 测试边界（已知不足）

- **altChunk 真实样本 E2E**：当前用普通脚本文本与 `renderAltChunks: false`
  断言安全选项生效，尚未准备真实 altChunk 样本做浏览器级验证。
- **编辑器上传控件**：插图 E2E 通过 API 造数覆盖“保存后仍显示”链路；
  编辑器内上传按钮的插入行为由 Vitest 单测覆盖，未做浏览器级文件选择 E2E。
- **生产静态资源**：已核验 `npm run build` 产物包含本地 Vditor/lute 资源，
  尚未在离线生产服务器上做浏览器 E2E。

### 8.5 全分支复审修复（Task6 收口）

| 编号 | 问题 | 修复 | 覆盖测试 |
| --- | --- | --- | --- |
| I1 | 只读用户打开文档不换签，24h 后图片 403 | 所有 `can_preview` 且当前版本为 md/markdown/txt 的阅读都换签，历史版本不换签 | `document-view-images.spec.js` 只读换签、历史版本不调用 |
| I2 | 换签只按文件名匹配，跨文档同名图片被误替换 | 正则捕获文档 ID，仅替换当前文档 URL | `document-view-images.spec.js` 跨文档同名保留 |
| I3 | 编辑/保存/下载与 Vditor 工具按钮小于 44px、焦点环被清空 | 业务按钮与 Vditor 工具按钮扩到 44×44，补 2px accent + 2px offset 焦点环 | E2E 几何断言（含 375 档无横向滚动） |
| I4 | 上传期间切换文档/版本，旧响应插入当前编辑器 | 上传开始捕获 documentId/versionId，返回后不一致则丢弃 | `markdown-editor.spec.js` 文档/版本切换两例 |
| I5 | 未知大小 docx 被按 0 字节放行 | 无法确定大小时拒绝渲染并抛错，正常 Blob/ArrayBuffer 路径不变 | `preview.spec.js` 未知对象拒绝且不调用 renderAsync |
| M1 | 永久删除文档遗留 `images/` | `purge_document_nodes` 只删除 `documents/<id>/images/` | `test_recycle_bin.py` 图片目录删除、同目录其它文件保留 |
| M2 | 异步编辑器加载失败仍可保存旧正文 | 错误态显示“编辑器加载失败，请重试”并禁用保存 | `document-editor-error.spec.js` |
| M3 | 规格状态仍为“待评审” | 改为“已实施并验收（2026-12-08）” | 文档核对 |

### 8.6 E2E 上传目录隔离（验收中发现并修复）

阶段十七新增插图 E2E 后暴露一个既有隐患：E2E 后端与清理脚本原先共用
`backend/uploads`，而清理按 `E2E%` 节点删除文档时会连带删除
`documents/<id>/images/`。由于 E2E 库与业务库的文档 ID 各自递增，清理
可能误删同 ID 业务文档的插图。

修复：

- `run_e2e_server` 与 `e2e_cleanup` 默认使用独立目录 `backend/uploads_e2e`，
  并注入 `UPLOAD_FOLDER`；
- 清理脚本在任何删除动作前校验上传目录，拒绝业务 `backend/uploads`
  及其子目录（`realpath` + `commonpath`）；
- `backend/uploads_e2e/` 已加入 `.gitignore`，随 E2E 轮次独立清理。

验收：全量 E2E 后业务 `backend/uploads` 文件数 1756 → 1756，E2E 目录独立；
业务库无 `E2E%` 节点。
