# 阶段十八实施计划：行附件入口闭环

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development
> (recommended) or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 让附件在“新增行保存后”和“编辑行”都有直接入口，且不建附件字段也能上传。

**Architecture:** 复用现有 `attachments` 表与文件存储；`field_id` 允许 NULL 作为默认槽位。
后端只放宽 `field_id` 必填校验并补默认槽位序列化/导出；前端在 `RowDrawer` 内嵌附件区，
表格附件列改为显眼入口，`AttachmentPanel` 补合计/缩略图/44px。

**Tech Stack:** Vue 3、Vite 7、Vitest 5、Playwright、Flask、SQLAlchemy

**Spec:** `docs/superpowers/specs/2026-12-09-phase18-attachment-entry.md`

## Global Constraints

- 不改数据库表结构、不改权限模型、不改上传白名单与 100MB 上限。
- 保留“先保存行、再上传附件”：未保存行不渲染上传控件。
- 不改已有 `data-test` / `aria-label` / 按钮文案；新增控件需有可访问名称。
- 颜色走 CSS 变量；常规表面禁止 `backdrop-filter`；点击目标 ≥44px；
  焦点环 2px accent + 2px offset；动效 160–240ms，`prefers-reduced-motion` 关闭。
- 前端命令在 `frontend` 目录用 `npm`；后端用 `.\.venv\Scripts\python.exe`。
- pytest 串行，禁止 `-n` / xdist；E2E 串行 `--workers=1`。
- 每个 Task 完成即回写复选框并 `git add <具体文件>` 提交，禁止 `git add .`。
- 提交格式：`<type>(table|frontend): TaskN <简述>（pytest N passed）`。

## 文件结构

| 文件 | 职责 |
| --- | --- |
| `backend/services/attachments.py` | 默认槽位、按槽位列表、缩略图所需元数据 |
| `backend/routes/tables.py` | 上传 `field_id` 可选 |
| `backend/services/table_rows.py` | 行序列化补 `_attachments` |
| `backend/services/table_export.py` | 默认附件列与 ZIP 打包 |
| `backend/services/tables.py` | 删除附件字段时迁移附件到默认槽位 |
| `frontend/src/components/RowDrawer.vue` | 抽屉内附件区 |
| `frontend/src/components/AttachmentPanel.vue` | 合计、缩略图、44px |
| `frontend/src/components/DataTable.vue` | 附件单元格入口 |
| `frontend/src/views/TableView.vue` | 接线、保存后展开附件、虚拟附件列 |
| `frontend/src/api/tables.js` | 上传支持可选 fieldId、缩略图 Blob |

---

### Task 1: 后端默认附件槽位

**Files:**
- Modify: `backend/services/attachments.py`
- Modify: `backend/routes/tables.py`
- Modify: `backend/services/table_rows.py`
- Modify: `backend/services/table_export.py`
- Modify: `backend/services/tables.py`
- Modify: `tests/test_attachments.py`（新增或既有）

- [x] **Step 1: 写失败测试**
  - 不建附件字段的表：上传不带 `field_id` → 201，`attachment.field_id is None`；
    文件落在 `attachments/<table_id>/<row_id>/default/`。
  - `list_row_attachments` 返回 `{None: [...]}`，行序列化含 `_attachments`。
  - 删除附件字段：其附件 `field_id` 置 NULL，文件仍在。
  - 导出无附件字段的表：表头末尾有“附件”列，值为文件名。
- [x] **Step 2: 运行确认红灯**
- [x] **Step 3: 实现**
  - `save_attachment(meta, field, ...)` 允许 `field=None`，目录用 `default`。
  - 路由 `field_id` 可选；传了就必须是 attachment 字段。
  - `list_row_attachments` 用 `item.field_id` 作键（None 保留）。
  - `_row_to_dict` 增加 `_attachments`。
  - 导出补默认附件列；`include_attachments` 一并打包。
  - `tables.py` 删除附件字段时把 `Attachment.field_id` 置 NULL。
- [x] **Step 4: 跑聚焦与全量 pytest**
- [x] **Step 5: 提交**

### Task 2: 行抽屉附件区

**Files:**
- Modify: `frontend/src/components/RowDrawer.vue`
- Modify: `frontend/src/views/TableView.vue`
- Modify: `frontend/tests/document.spec.js` 或新增 `frontend/tests/row-drawer-attachments.spec.js`

- [x] **Step 1: 写失败测试**
  - 新增行：显示“保存后可添加附件”，无 file input。
  - 编辑行：显示附件列表与“上传附件”，触发 upload 事件携带槽位。
  - 只读：无上传/删除。
  - 新增行保存成功后：抽屉保持打开，附件区出现，焦点在“上传附件”。
- [x] **Step 2: 运行确认红灯**
- [x] **Step 3: 实现**
  - `RowDrawer` 增 `attachments`、`canEdit`、`rowSaved`、`uploading`。
  - 附件区可折叠；375 档内部滚动。
  - `TableView.saveRow` 新增行成功后不关闭抽屉，改为 `rowSaved=true` 并加载附件。
  - 附件上传/删除事件由 `TableView` 处理，复用现有 API。
- [x] **Step 4: 跑 Vitest 与 build**
- [x] **Step 5: 提交**

### Task 3: 表格入口与面板体验

**Files:**
- Modify: `frontend/src/components/DataTable.vue`
- Modify: `frontend/src/components/AttachmentPanel.vue`
- Modify: `frontend/src/views/TableView.vue`
- Modify: `frontend/src/api/tables.js`
- Modify: `frontend/tests/attachment-panel.spec.js`

- [x] **Step 1: 写失败测试**
  - 空附件单元格显示“添加附件”。
  - 面板显示“共 N 个，合计 X MB”。
  - 图片附件显示缩略图 `<img>`。
  - 上传按钮高度 ≥44。
- [x] **Step 2: 运行确认红灯**
- [x] **Step 3: 实现**
  - 无附件字段时表格追加虚拟“附件”列。
  - 面板按槽位标题、合计、缩略图；object URL 在关闭/卸载时 revoke。
  - 上传按钮 44px；下载/删除 44×44 点击区。
  - 上传中禁用重复提交。
- [x] **Step 4: 跑 Vitest 与 build**
- [x] **Step 5: 提交**

### Task 4: 全量验收与文档回写

**Files:**
- Modify: `frontend/e2e/phase18.spec.js`（新增）
- Modify: `docs/superpowers/plans/README.md`
- Modify: `README.md`
- Modify: `docs/superpowers/specs/2026-12-09-phase18-attachment-entry.md`
- Modify: `docs/superpowers/plans/2026-12-09-ds-system-phase18-plan.md`

- [x] **Step 1: 新增 E2E**
  - 无附件字段建表 → 新增行保存 → 抽屉内上传 → 关闭 → 表格显示“1 个附件”
    → 重新打开行仍可见 → 下载成功。
  - 有附件字段建表 → 上传仍归对应字段。
  - 只读用户看不到上传/删除。
- [x] **Step 2: 全量 pytest / Vitest / E2E / build / contrast**
- [x] **Step 3: 视觉核对 1440/768/375（抽屉附件区、面板缩略图、表格入口）**
- [x] **Step 4: 回写计划复选框与规格“实施结果”**
- [x] **Step 5: 提交并打 tag**

## 自检

| 规格条目 | 对应 Task |
| --- | --- |
| 默认附件槽位、无字段可传 | Task1 |
| 新增行保存后附件入口 | Task2 |
| 编辑行附件管理 | Task2 |
| 表格空态“添加附件” | Task3 |
| 合计大小、缩略图、44px | Task3 |
| 只读用户仅下载 | Task2 + Task4 |
| 删除字段迁移、删除行清理 | Task1 |
| 导出默认附件列 | Task1 |
