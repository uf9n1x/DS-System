# 阶段十四 试用问题收口 规格

- 日期：2026-12-07
- 归属：阶段十四（一期试用反馈修复）
- 状态：**已通过评审**（2026-12-07，见 `reviews/2026-12-07-phase14-spec-review.md`），
  C-1~C-5 已并入本文
- 前置：阶段十三完成，tag `v0.13-phase13`；基线 pytest 454 / Vitest 67 / E2E 36
- 触发原因：用户在真实业务库上试用，提交 7 条问题；已逐条复现并定位根因（见第一节）

---

## 一、问题核对结论（已复现，2026-12-07）

| 编号 | 用户描述 | 复现结果 | 根因（file:line） |
| --- | --- | --- | --- |
| P14-01 | 新建子分类等输入框必须先点住才能输入 | **成立**：打开「新建子分类」后 `document.activeElement` 是「更多」按钮；点击输入框后焦点仍被抢回按钮 | `CategoryView.vue` 的 `onDocumentClick` 对任何外部点击都调用 `closeMore()`，而 `closeMore()` 无条件 `nextTick` 聚焦「更多」按钮；弹窗被 Teleport 到 body，点它也算「外部点击」 |
| P14-02 | 授权面板权限显示英文 view/edit | **成立**：`AclPanel.vue` 直接渲染 `panel.permission` 与 `level` 原值 | `AclPanel.vue` 无中文映射 |
| P14-03 | 列表分不清表格/文档/上传文件/图片 | **成立**：节点 payload 只有 `node_type`，无文件名/扩展名/字段数；卡片只显示「分类/资料表/文档」 | `backend/services/nodes.py:_payload()` 未带展示元数据；`ContentCard.vue` 仅显示类型文案 |
| P14-04 | 几十个字段时前端显示效果未知 | **成立且有硬伤**：40 字段表渲染 39 个筛选输入框，工具栏高 344px，表格顶部在 578px（720px 视口）；表格 `scrollWidth 2726 / clientWidth 932`，操作列在最右需横向滚动 | `TableView.vue` 为每个可搜索字段渲染一个输入框；`DataTable.vue` 无首列/操作列固定 |
| P14-05 | 下载导入模板提示失败 | **成立**：含 attachment/date 字段的表下载模板返回 **500**，后端日志 `UnicodeEncodeError: 'latin-1' codec can't encode` | `routes/tables.py` 把中文提示塞进响应头 `X-Template-Note`，HTTP 头只能 latin-1。**同类隐患**：`X-Export-Hint`（>5 万行导出）也写中文，同样会 500 |
| P14-06 | 导出含附件打开损坏 | **成立**：后端返回 zip（`PK\x03\x04`），前端固定命名为 `.xlsx` | `TableView.vue:exportData()` 忽略 `include_attachments`，文件名恒为 `.xlsx` |
| P14-07 | test 用户看不到 md 预览，admin 可以；md 图片怎么办 | **成立**：view 权限用户打开 md 显示「该类型不支持在线预览」；admin 看到的是 `<pre>` 原文，图片不渲染 | `DocumentReader.vue` 用 `document.can_edit_text` 控制正文渲染（该字段要求 edit 权限）；md 未做 Markdown 渲染 |

---

## 二、范围

**In**：`backend/services/nodes.py`、`backend/routes/tables.py`、`frontend/src`、`frontend/e2e`、`frontend/tests`、
本阶段文档。

**Out**：
- 数据库表结构变更（不新增列、不迁移）
- 新增 API 路由（只扩展现有响应字段）
- 树接口分页、回收站、权限模型调整
- 整体视觉重做（沿用现有 Arctic Glass 设计系统，只做信息层级与交互修复）

---

## 三、设计方向（frontend-design）

- **目的**：让「资料库」在高密度数据下仍然一眼可读、可操作。
- **调性**：工业实用（Industrial / utilitarian）——现有 Arctic Glass 的克制蓝白体系内，
  用等宽数字、发丝线、明确类型徽章提升信息密度，不引入新的视觉语言。
- **记忆点**：每条内容卡片都能在**不点开**的情况下回答「它是什么、多大、多少字段/行」。
- **约束**：沿用现有 CSS 变量（`--accent` / `--ink-*` / `--line-*` / `--space-*`），
  不新增字体；正文对比度 ≥ 4.5:1；所有新增交互可键盘到达；动效 150–200ms 且尊重
  `prefers-reduced-motion`。

---

## 四、行为契约

### P14-01 弹窗输入焦点（P1）

1. `CategoryView.closeMore()` 改为 `closeMore({ restoreFocus = false } = {})`：
   - ESC 关闭菜单时传 `restoreFocus: true`（保留现有「ESC 后焦点回到更多按钮」的 E2E）；
   - 外部点击与 `run(action)` 一律 `false`，不得抢 `PromptDialog` / `ConfirmDialog` 的焦点。
   **禁止**在菜单已卸载后再判断 `document.activeElement`（此时焦点通常已是 body，判断会失效）。
2. `PromptDialog` 打开后聚焦输入框，并在下一帧再兜底一次（防止父级 `nextTick` 抢焦点）；
   默认值全选。
3. 重命名、上传文档标题、新建分类/子分类等所有走 `ui.prompt` 的入口行为一致。

**验收**：E2E 打开「新建子分类」后 `document.activeElement` 是输入框；不点击直接键盘输入可见；
分类页「重命名」同样；分类页「删除」确认弹窗打开后焦点不在「更多」按钮。

### P14-02 权限中文化（P1）

1. 新增统一映射：`view=只读`、`edit=可编辑`、`manage=可管理`。
2. `AclPanel` 的「当前有效权限」「可授范围」「直接授权下拉」「继承授权条目」全部显示中文；
   `option` 的 value 仍传英文枚举，展示用中文。
3. 分类页、资料表页、文档页已有的权限徽章复用同一映射，避免多处重复。

**验收**：Vitest 断言 AclPanel 不出现裸 `view/edit/manage`；E2E 授权面板可见「只读/可编辑/可管理」。

### P14-03 列表类型与来源识别（P1）

1. 后端在节点 payload 中补充展示元数据（只加字段，不改既有字段语义）：
   - document 节点：`filename`（当前版本原始文件名）、`extension`（小写扩展名）、
     `file_kind`（`preview` / `image` / `attachment`）。
   - table 节点：`field_count`（未删除字段数）、`row_count`。
   - category 节点：`child_count`（未删除直接子节点数）。
2. **两个入口都要覆盖**：根分类走 `build_tree()`（`/tree`），非根分类走
   `node_children()`（`/children`）。必须先把 `node_id -> 元数据` 批量映射建好再序列化，
   禁止在 `_payload()` 或 `serialize_node()` 里按节点查库。
   补查询次数测试：1 个子节点与 50 个子节点的 SQL 次数相同。
3. `ContentCard` 展示：
   - 文档：类型图标 + 扩展名徽章（PDF / MD / TXT / DOCX / XLSX / ZIP / 图片…）；
   - 资料表：「数据库表」标识 + `N 字段 · M 行`；
   - 分类：「N 项」。
4. `child_count` 统计**当前用户可见的直接子节点数**（复用 `hidden_ids` / 可见性过滤结果），
   不能直接 `COUNT(*)` 未删除子节点，否则会泄漏保密/无权节点的存在。
5. 受限节点（`restricted=True`）仍只显示名称与类型，返回键集合不得新增
   `filename`/`extension`/`file_kind`/`field_count`/`row_count`/`child_count`。

**验收**：E2E 分类页同时放 md/pdf/xlsx 文档与一张表，卡片无需点开即可读到扩展名与字段/行数。

### P14-04 多字段资料表（P1）

1. 筛选区默认**收起**：工具栏只保留「筛选」按钮（带已生效条件数量）与已生效条件 chips。
   点击后在工具栏下方展开筛选面板：字段按网格排布（桌面 3 列 / 窄屏 1 列），面板最大高度
   40vh 内部滚动；「应用」「清空」固定在面板底部。
2. 已生效条件 chips 最多展示 2 行，超出显示「还有 N 个条件」并可展开，避免 chips 再次撑高工具栏。
3. `DataTable`：
   - 表格改 `border-collapse: separate; border-spacing: 0`（collapse 下 sticky 边框会消失）；
   - 首列 `position: sticky; left: 0`，操作列 `position: sticky; right: 0`；
   - sticky 单元格必须有**不透明背景**（含 hover / 斑马纹状态），
     `z-index`：普通单元格 1、首列/操作列 2、表头 3、表头与 sticky 列交叉单元格 4；
   - 单元格省略放在内层 `span`（`max-width: 240px; overflow: hidden; text-overflow: ellipsis`），
     并保留 `title`；
   - 表头吸顶保持不变。
4. 40 字段时表格顶部必须进入首屏（720px 视口下 ≤ 420px）。

**验收**：E2E 40 字段表：筛选输入默认不可见；工具栏高度 ≤ 120px；表格顶部 ≤ 420px；
横向滚动存在；用 `elementFromPoint` 断言操作按钮中心点命中的是按钮本身（未被首列遮挡），
且实际点击能打开行编辑抽屉。

### P14-05 自定义中文响应头导致 500（P1）

1. 后端不得把中文直接写入响应头。`X-Template-Note` 与 `X-Export-Hint` 都改为
   percent-encoded ASCII，并分别新增 `X-Template-Note-Encoded: 1` /
   `X-Export-Hint-Encoded: 1` 表明前端需要解码。
2. 前端下载模板改用带响应头的请求，解码 `X-Template-Note` 后用 info toast 展示；
   导出成功后解码 `X-Export-Hint` 再展示；解码失败时忽略提示，不影响文件下载。
3. 模板下载失败时展示后端真实原因（沿用 `attachBlobError`）。
4. `backend/app.py` 的 CORS `expose_headers` 增加上述四个头，兼容跨域部署。

**验收**：pytest 断言含 attachment/date 字段时响应头可被 latin-1 编码且解码后提示正确；
pytest 覆盖 `X-Export-Hint` 的编码/解码（可用 monkeypatch 把阈值调到 1 行触发）；
E2E 该表能成功下载 `*.xlsx` 且提示出现。

### P14-06 导出含附件文件名（P1）

1. `include_attachments=true` 时，前端文件名必须为 `.zip`；普通导出仍为 `.xlsx`。
2. 菜单文案改为「导出含附件（ZIP）」，成功后 toast 说明「ZIP 内含 Excel 与附件」。
3. 若后端未来改为其它容器格式，以响应 `Content-Type` 为准（`application/zip` → `.zip`）。

**验收**：E2E 捕获下载文件名以 `.zip` 结尾、首 4 字节 `PK\x03\x04`；普通导出仍为 `.xlsx`。

### P14-07 只读预览与 Markdown（P1）

0. 依赖固定为 `markdown-it`（解析）+ `dompurify`（净化），并提交 `package-lock.json` 变更。
1. 正文预览不再依赖 `can_edit_text`：
   - `txt`：只读 `<pre>`；
   - `md`：渲染为净化后的 HTML；
   - 编辑按钮仍只在 `can_edit_text` 时出现。
2. Markdown 渲染范围：标题、段落、粗斜体、列表、引用、代码块、表格、链接、图片、分隔线。
   **已知限制**：后端 `normalize_text()` 会逐行 `strip()`，嵌套列表/缩进代码块的缩进会丢失；
   本阶段验收只保证标题、段落、列表、fenced code、表格。若要完整保真，另立阶段保留 md 原文。
3. 安全：渲染结果必须经 DOMPurify 净化，禁止 `script` / `iframe` / `on*` / `javascript:`；
   外链统一 `target="_blank" rel="noopener noreferrer"`；禁止 `style` / `class` 透传。
4. 图片：
   - `http(s)` 与 `data:image/*` 正常渲染；外链图片加 `loading="lazy"` 与
     `referrerpolicy="no-referrer"`；
   - 相对路径图片无法解析（上传的 md 未打包图片资源），替换为占位提示
     「相对路径图片需改为可访问链接」，保留 alt 文本；
   - 图片加载失败时显示 alt 文本。
5. 编辑态仍是原始 Markdown 文本框（所见即所得不在本阶段）。

**验收**：E2E 使用 `data:image/png;base64,...` 固定样例（禁止依赖外网），
view 权限用户可见 `<h1>`、正文与 `<img>`；文档内 `<script>`、`onerror`、`javascript:` 不执行；
相对图片显示占位提示。Vitest 覆盖净化与图片策略。

---

## 五、验收判据汇总

| 编号 | 判据 | 验证方式 |
| --- | --- | --- |
| P14-01 | 弹窗打开后可直接键盘输入 | E2E ×2（新建子分类 / 重命名） |
| P14-02 | 授权面板全中文 | Vitest + E2E |
| P14-03 | 卡片显示扩展名与字段/行数 | E2E + 截图 |
| P14-04 | 40 字段不淹没表格、操作列可见 | E2E 几何量 + 截图 |
| P14-05 | 含特殊字段的表模板可下载 | pytest + E2E |
| P14-06 | 含附件导出为 .zip 且可解压 | E2E + pytest（既有） |
| P14-07 | view 用户可预览 md，图片与净化正确 | E2E + Vitest |

### 权限中文映射（P14-02 补充）

- 抽 `frontend/src/utils/permission.js` 的 `permissionLabel(value)`；
  `view=只读`、`edit=可编辑`、`manage=可管理`，未知值原样返回。
- 替换 `AclPanel.vue`、`ContentCard.vue`、`PermissionBadge.vue`、`CategoryView.vue`、
  `TableView.vue`、`DocumentView.vue` 的重复映射。
- Vitest 断言下拉 `option.value` 仍为英文枚举、显示文本为中文，并覆盖继承授权条目；
  禁止只断言“文本里没有英文”这种会因空字符串而假绿的写法。

---

## 六、数据变更

**无数据库结构变更。** P14-03 只扩展现有接口响应字段。

---

## 七、风险与对策

| 风险 | 说明 | 对策 |
| --- | --- | --- |
| Markdown XSS | 用户上传的 md 可能含恶意 HTML | DOMPurify 白名单 + E2E 断言 `window.__pwned` 未定义 |
| 节点 payload 变慢 | 每个节点查文件名/字段数会 N+1 | 批量查询并按 node_id 建映射，补一条查询次数测试 |
| sticky 列兼容性 | 双 sticky 在旧浏览器可能错位 | 仅用 `position: sticky` + `left/right`，不依赖新 API；E2E 几何量断言 |
| 筛选面板交互回归 | 收起后旧 E2E 直接填输入框会失效 | 更新既有用例：先点「筛选」再填；保留「筛选」按钮可访问名称 |
| 导出文件名判断 | 未来后端换容器格式 | 以 `Content-Type` 为主、`include_attachments` 为辅 |

---

## 八、开放问题（实现前需确认）

1. **md 相对路径图片**：本规格定为「占位提示 + alt」，不做图片打包/重写。若需要支持，
   必须在上传 md 时解析并一并保存图片资源，属于新功能，建议另立阶段。
2. **权限中文文案**：`manage` 译「可管理」，与现有徽章一致；若希望更口语（如「管理员」）请指出。
