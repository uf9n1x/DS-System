# 阶段十九实施计划：个人页与表格批量操作

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development
> (recommended) or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 用个人页取代锁死的改密页，并给资料表补上复选框、批量删除与选中导出。

**Architecture:** 个人页复用现有 `change-password` 接口，新增 `PATCH /api/auth/me` 改邮箱；
批量删除复用行删除钩子清理附件；选中导出复用 `list_rows` 增加 `row_ids` 条件。
全部为增量改动，不改表结构、不改权限模型。

**Tech Stack:** Vue 3、Vite 7、Vitest 5、Playwright、Flask、SQLAlchemy

**Spec:** `docs/superpowers/specs/2026-12-09-phase19-profile-batch-rows.md`

## Global Constraints

- 不改数据库表结构、不改权限模型、不改上传白名单与 100MB 上限。
- 不做真头像上传；个人页头像沿用用户名首字母。
- 不改已有 `data-test` / `aria-label` / 按钮文案；新增控件需有可访问名称。
- 颜色走 CSS 变量；常规表面禁止 `backdrop-filter`；点击目标 ≥44px；
  焦点环 2px accent + 2px offset；动效 160–240ms，`prefers-reduced-motion` 关闭。
- 前端命令在 `frontend` 目录用 `npm`；后端用 `.\.venv\Scripts\python.exe`。
- pytest 串行，禁止 `-n` / xdist；E2E 串行 `--workers=1`。
- 每个 Task 完成即回写复选框并 `git add <具体文件>` 提交，禁止 `git add .`。
- 提交格式：`<type>(auth|frontend|table): TaskN <简述>（pytest N passed）`。

## 文件结构

| 文件 | 职责 |
| --- | --- |
| `backend/routes/auth.py` | 新增 `PATCH /api/auth/me` 改邮箱 |
| `backend/services/table_rows.py` | `delete_rows_bulk`、`list_rows` 支持 `row_ids` |
| `backend/routes/tables.py` | 批量删除路由、导出 `ids` 参数 |
| `backend/services/table_export.py` | `count_export_rows` / `export_table` 支持 `row_ids` |
| `frontend/src/views/ProfileView.vue` | 个人页（资料 + 邮箱 + 密码卡） |
| `frontend/src/components/PasswordForm.vue` | 从改密页抽出的密码表单 |
| `frontend/src/router/index.js` | `/profile` 路由、`/change-password` 重定向、守卫改跳 |
| `frontend/src/components/TopBar.vue` | “修改密码”→“个人设置” |
| `frontend/src/layouts/AppLayout.vue` | 面包屑 profile 分支 |
| `frontend/src/components/DataTable.vue` | 复选框列与选择事件 |
| `frontend/src/views/TableView.vue` | 选中状态、批量删除、选中导出 |
| `frontend/src/api/tables.js` | `batchDeleteRows`、导出 `ids` |

---

### Task 1: 个人页与改密合并

**Files:**
- Modify: `backend/routes/auth.py`
- Create: `frontend/src/views/ProfileView.vue`
- Create: `frontend/src/components/PasswordForm.vue`
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/src/components/TopBar.vue`
- Modify: `frontend/src/layouts/AppLayout.vue`
- Delete: `frontend/src/views/ChangePasswordView.vue`
- Create: `tests/test_auth_profile.py`
- Create: `frontend/tests/profile.spec.js`

- [x] **Step 1: 写失败测试**
  - `PATCH /api/auth/me`：改邮箱成功返回新邮箱；空字符串清空；非法格式 400；
    与他人重复 400；改自己当前邮箱不报重复；写审计 `auth.update_profile`。
  - 未登录访问返回 401。
  - `ProfileView`：展示用户名/角色/状态/注册时间；邮箱保存调用接口并更新 store；
    密码卡有“保存”与“取消”，取消清空输入且不跳转。
  - 路由：`/change-password` 重定向到 `profile` 且 `hash === '#password'`；
    `must_change_password` 用户访问 `/table/1` 被导向 `profile`。

- [x] **Step 2: 运行确认红灯**
  - `.\.venv\Scripts\python.exe -m pytest tests/test_auth_profile.py -q`
  - `cd frontend; npx vitest run tests/profile.spec.js`
  - 记录红灯原因必须是“接口 404 / 组件不存在”，不能是语法或环境错误。

- [x] **Step 3: 实现**
  - 后端 `PATCH /api/auth/me`：仅允许改 `email`；长度 ≤100；正则校验；
    唯一性排除自身；空串转 `None`；审计；`db.session.commit()`。
  - `PasswordForm.vue`：从 `ChangePasswordView` 抽取表单与强度条，
    props 无、emit `success`；包含“保存”与“取消”（取消清空并 emit `cancel`）。
  - `ProfileView.vue`：资料卡 + 邮箱表单 + `<PasswordForm id="password" />`；
    挂载时若 `route.hash === '#password'` 则滚动并聚焦原密码。
  - 路由：新增 `profile` 子路由；`/change-password` 改为重定向；
    守卫 `must_change_password` 时跳 `profile` 带 hash；删除 `ChangePasswordView` 导入。
  - `TopBar.vue` 菜单项改“个人设置” → `/profile`；`AppLayout` 面包屑加 profile。

- [x] **Step 4: 跑聚焦与全量 pytest + Vitest**
  - `.\.venv\Scripts\python.exe -m pytest -q`
  - `cd frontend; npm run test:unit`

- [x] **Step 5: 提交**
  - `git add` 上述具体文件，提交 `feat(auth): Task1 个人页与改密合并（pytest N passed）`

### Task 2: 批量删除后端

**Files:**
- Modify: `backend/services/table_rows.py`
- Modify: `backend/routes/tables.py`
- Modify: `tests/test_attachments.py` 或新增 `tests/test_table_batch_delete.py`

- [x] **Step 1: 写失败测试**
  - 删除 2 行（含默认槽位与附件字段附件）：返回 `deleted_rows=2`，
    附件记录与物理文件全部清理，`row_count` 递减 2。
  - 混合存在/不存在 id：`missing` 返回缺失 id，实际删除数正确。
  - 空 ids、超过 500 条、非法值 → 400；无 edit 权限 → 403。
  - 审计 `table.row.batch_delete` 可查。

- [x] **Step 2: 运行确认红灯**
  - `.\.venv\Scripts\python.exe -m pytest tests/test_table_batch_delete.py -q`

- [x] **Step 3: 实现**
  - `delete_rows_bulk(meta, user, ids)`：去重、上限 500、单条 `DELETE ... IN`、
    逐行调用 `ROW_DELETE_HOOKS`、累计附件数、更新 `row_count`。
  - 路由 `POST /api/tables/<id>/rows/batch-delete`：`edit` 权限、
    参数校验、审计、`commit`。

- [x] **Step 4: 跑聚焦与全量 pytest**
- [x] **Step 5: 提交** `feat(table): Task2 行批量删除（pytest N passed）`

### Task 3: 选中导出后端

**Files:**
- Modify: `backend/services/table_rows.py`
- Modify: `backend/services/table_export.py`
- Modify: `backend/routes/tables.py`
- Modify: `tests/test_tables_api.py` 或新增 `tests/test_table_export_ids.py`

- [x] **Step 1: 写失败测试**
  - `ids=1,3` 只导出这两行；行序遵循 `sort_by/sort_dir`。
  - `ids` 与 `f_` 同时出现时忽略筛选。
  - 非法 id 忽略；全部无效返回 400；超过 5000 返回 400。
  - `include_attachments=true` 时 ZIP 只含选中行附件。
  - `X-Export-Rows` 等于实际导出行数。

- [x] **Step 2: 运行确认红灯**
- [x] **Step 3: 实现**
  - `list_rows(..., row_ids=None)`：拼接 `id IN (...)`，与 `filters` 互斥。
  - `count_export_rows(meta, filters=None, row_ids=None)`。
  - `export_table(..., row_ids=None)`，`_collect_rows` 透传。
  - 路由解析 `ids`（逗号分隔、去重、上限 5000），传给服务层与审计。

- [x] **Step 4: 跑聚焦与全量 pytest**
- [x] **Step 5: 提交** `feat(table): Task3 选中行导出（pytest N passed）`

### Task 4: 表格复选框与选中条

**Files:**
- Modify: `frontend/src/components/DataTable.vue`
- Modify: `frontend/src/views/TableView.vue`
- Modify: `frontend/tests/table.spec.js`

- [x] **Step 1: 写失败测试**
  - 表头复选框 `aria-label="全选本页"`，行复选框 `aria-label="选择第 N 行"`。
  - 全选当前页触发 `select-page(true)`；半选状态 `indeterminate`。
  - `selectedIds` 命中行显示选中态。
  - `TableView` 选中后出现“已选 N 行”，翻页后选择保留，“清空选择”归零。

- [x] **Step 2: 运行确认红灯**
- [x] **Step 3: 实现**
  - `DataTable` 首列 44px sticky 复选框列；`selectedIds` prop；
    `select-row` / `select-page` 事件；`indeterminate` 绑定。
  - `TableView` `selectedIds = ref(new Set())`；全选当前页；选中条；
    行删除后同步移除。
  - 375 档选中条换行，复选框不挤压操作列。

- [x] **Step 4: 跑 Vitest 与 build**
- [x] **Step 5: 提交** `feat(frontend): Task4 表格复选框与选中条（pytest N passed）`

### Task 5: 前端批量删除与选中导出接线

**Files:**
- Modify: `frontend/src/views/TableView.vue`
- Modify: `frontend/src/api/tables.js`
- Modify: `frontend/tests/table-selection.spec.js`

- [x] **Step 1: 写失败测试**
  - 批量删除调用 `batchDeleteRows` 并传选中 ids；成功后清空选择、刷新列表、toast 汇总。
  - 当前页选中时确认文案含行数与附件数；跨页时不含具体附件数。
  - 选中导出参数含 `ids`、不含 `f_`；成功提示“已导出选中 N 行”。

- [x] **Step 2: 运行确认红灯**
- [x] **Step 3: 实现**
  - `api/tables.js` 增 `batchDeleteRows(id, ids)`；`exportBlobWithMeta` 支持 `ids`。
  - `TableView` 批量删除确认、调用、清理；导出按选中态分支。
- [x] **Step 4: 跑 Vitest 与 build**
- [x] **Step 5: 提交** `feat(frontend): Task5 批量删除与选中导出接线（pytest N passed）`

### Task 6: 全量验收与文档回写

**Files:**
- Create: `frontend/e2e/phase19.spec.js`
- Modify: `docs/superpowers/plans/README.md`
- Modify: `README.md`
- Modify: `docs/superpowers/specs/2026-12-09-phase19-profile-batch-rows.md`
- Modify: `docs/superpowers/plans/2026-12-09-ds-system-phase19-plan.md`

- [x] **Step 1: 新增 E2E**
  - 个人页：改邮箱成功、非法邮箱报错、改密取消可返回。
  - 强制改密用户登录后落在 `/profile#password`，可取消/登出；改密后恢复浏览。
  - 批量删除：造 3 行（含附件），选 2 行删除，确认文案、列表与附件清理正确。
  - 选中导出：选 2 行导出，`X-Export-Rows` 为 2。

- [x] **Step 2: 全量 pytest / Vitest / E2E / build / contrast**
- [x] **Step 3: 视觉核对 1440/768/375（个人页、选中条、复选框列）**
- [x] **Step 4: 回写计划复选框与规格“实施结果”**
- [x] **Step 5: 提交（tag `v0.19-phase19` 由控制方审查后统一创建）**

## 自检

| 规格条目 | 对应 Task |
| --- | --- |
| 个人页展示与邮箱修改 | Task1 |
| 改密并入个人页、可取消返回 | Task1 |
| 强制改密不再锁死 | Task1 |
| 复选框、全选当前页、跨页保留 | Task4 |
| 批量删除与附件清理 | Task2 + Task5 |
| 选中导出（xlsx / ZIP） | Task3 + Task5 |
| 三档视觉与可访问性 | Task4 + Task6 |

