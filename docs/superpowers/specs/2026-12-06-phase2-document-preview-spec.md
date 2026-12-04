# 二期 B3 规格增补：文档预览升级

- 日期：2026-12-06
- 归属：阶段十二 Wave B 候选 B3（D-2 决策排序第四）
- 状态：**已实现**
- 前置：B2 已完成，全量 pytest 446 passed

---

## 一、现状（实测）

`DocumentReader.vue` 对 `.pdf` 与 `.docx` 统一用 `<iframe :src="blobUrl">`：

| 格式 | 实际结果 | 问题 |
| --- | --- | --- |
| `.pdf` | 依赖浏览器内置 PDF 查看器 | 部分浏览器/内嵌 WebView 直接触发下载或空白；无法控制页数；大文件全量加载 |
| `.docx` | **浏览器不支持** | iframe 内显示下载提示或空白，等于"没有预览" |
| `.jpeg/.png` | `<img>` | 正常 |
| `.md/.txt` | 可编辑正文 | 正常 |

`mammoth@1.13.0` 与 `pdfjs-dist@6.5.438` 已在 `package.json`（一期就装了但未使用）。

## 二、目标

| 格式 | 目标渲染方式 |
| --- | --- |
| `.docx` | `mammoth.convertToHtml()` → 净化后以 HTML 渲染（保留标题/段落/表格/加粗） |
| `.pdf` | `pdfjs-dist` 渲染到 `<canvas>`，支持翻页与页数上限 |
| `.jpeg/.png/.md/.txt` | 保持现状（不改） |

## 三、行为契约

### 3.1 docx

1. 用 `mammoth.convertToHtml({ arrayBuffer })` 得到 `value`（HTML）与 `messages`（警告）；
2. HTML 必须经**白名单净化**后才允许 `v-html` 渲染 —— 白名单元素
   `p, h1~h6, ul, ol, li, table, thead, tbody, tr, td, th, strong, em, u, s, br, hr, img, blockquote, code, pre`；
   属性只允许 `img[src]` 且 `src` 必须为 `data:image/` 开头；其余属性（含 `style`、`class`、`on*`）一律剥离；
3. 净化后若为空（例如纯图片文档且图片被剥离），回退到"下载"提示，不显示空白；
4. `messages` 中的警告折叠显示为"有 N 处格式未完全保留"，不阻断渲染。

### 3.2 pdf

1. 用 `pdfjs-dist` 渲染，**默认只渲染前 20 页**，超出时显示"仅预览前 20 页，共 N 页"并提示下载；
2. 单个 PDF 文件大小上限 **20 MB**，超过时直接提示下载（不尝试渲染）；
3. 渲染按当前容器宽度等比缩放，`devicePixelRatio` 上限取 2（避免 4K 屏显存爆）；
4. 组件卸载/切换版本时必须 `pdf.destroy()` 并释放 canvas，防止内存泄漏；
5. 渲染失败（损坏文件/加密）显示"无法预览，请下载后查看"。

### 3.3 通用

- 两种渲染都在 `onUnmounted` 与 `watch(version.id)` 时清理资源；
- 预览失败不抛 500，只在组件内展示可读提示（`GuardedClient` 守卫不受影响，因为不涉及后端变更）。

## 四、验收判据

1. `.docx` 渲染出 HTML 且包含原文案；`<script>`、`onerror=`、`javascript:` 等被剥离；
2. `.pdf` 渲染出 `canvas`，页数超过 20 时只渲染 20 页并显示提示；
3. 21 MB 的 PDF 不进入渲染路径，直接提示下载；
4. 组件卸载后 `pdf.destroy()` 被调用（用 spy 断言）；
5. 现有 `DocumentView` 的 txt/md 编辑、图片预览、下载行为不变；
6. Vitest 37 → 增加 ≥6 例；全量 pytest 不受影响。

## 五、数据变更

**无后端变更、无表结构变更、无新接口。** 纯前端。

## 六、回滚

代码回退即可（`DocumentReader.vue` + 新增 `utils/preview.js`）。无数据影响。

## 七、明确不做

| 项 | 原因 |
| --- | --- |
| `.doc`（旧二进制）/`.xls`/`.ppt` | 后端上传白名单本身不含这些格式 |
| 服务端转 PDF/图片 | 需要 LibreOffice 等外部依赖，部署复杂度远超收益 |
| PDF 全文搜索/选词 | `pdfjs` 支持但需要文本层，与"只看不改"的目标无关 |
| docx 图片精确定位/页眉页脚 | mammoth 有意丢弃这些（它面向语义化 HTML），属已知取舍 |
| 预览缓存 | 每次进入重新渲染，20 页内耗时可接受；缓存会引入失效复杂度 |

---

## 八、实施结果（2026-12-06 回写）

**已交付。Vitest 37 → 51 passed（+14）；E2E 23 → 25 passed / 0 skipped；pytest 保持 446 passed。**

### 8.1 改动清单

| 文件 | 改动 |
| --- | --- |
| `frontend/src/utils/preview.js`（新增） | `isPdf` / `isDocx` / `sanitizeDocxHtml` / `renderDocx` / `renderPdf`；常量 `PDF_MAX_BYTES` / `PDF_MAX_PAGES` / `PDF_MAX_DPR` |
| `frontend/src/components/DocumentReader.vue` | 去 iframe；docx 走净化 HTML，pdf 走 canvas；新增 `renderPreview()` / `releasePdf()`；`onBeforeUnmount` 与版本切换时清理 |
| `frontend/tests/preview.spec.js`（新增 14 例） | 格式判定、XSS 净化、docx 渲染、pdf 页数/体积/dpr/destroy |
| `frontend/e2e/ui-regression.spec.js`（+2 例） | 真实 docx（python-docx 造）与真实 25 页 PDF（reportlab 造）端到端 |

### 8.2 实施中发现并修正的两个坑

1. **pdfjs 在 Vite 下必须显式指定 worker**：不设 `GlobalWorkerOptions.workerSrc`
   会导致渲染静默失败，界面只显示"无法预览"。
   修正：`import('pdfjs-dist/build/pdf.worker.min.mjs?url')` 交给 Vite 作为静态资源处理。
   E2E 首轮就是这个原因失败（`canvas` 数量为 0），修好后 8 秒通过。
2. **`mammoth` 输出不能直接 `v-html`**：文档内容来自用户上传，`<script>`/`on*`/`javascript:`
   都会被执行。实现了 `sanitizeDocxHtml()` 白名单重建（丢弃未知标签但保留文字，
   避免"整段消失"）。E2E 用真实含 `<script>` 的 docx 断言 `window.__pwned` 未被污染。

### 8.3 产物体积

`npm run build` 后 `pdfjs` 被拆成独立 chunk：`pdf-DnloWjiT.js` 451.89 kB（gzip 135.88 kB），
按需加载 —— 不打开 PDF 文档的人不会下载这部分。

### 8.4 验证

| 判据 | 用例 |
| --- | --- |
| docx 渲染出 HTML 且含原文 | E2E `docx 渲染为 HTML 且脚本被剥离` |
| `<script>` / `on*` / `javascript:` 被剥离 | `tests/preview.spec.js` 4 例 + E2E 断言 `window.__pwned === undefined` |
| 未知标签保留文字 | `丢弃未知标签但保留其文字` |
| PDF 渲染 canvas | E2E `pdf 渲染出 canvas 且只预览前 20 页` |
| 超 20 页只渲染 20 页并提示 | 同上（25 页 PDF → 20 canvas + 「共 25 页」提示） |
| 超 20MB 不进入渲染 | `超过 20MB 直接拒绝，不进入渲染` |
| destroy 清理 canvas 与 pdf 资源 | `destroy 清理 canvas 并调用 pdf.destroy` |
| dpr 上限 2 | `dpr 上限为 2（避免高分辨率屏幕显存爆）` |
