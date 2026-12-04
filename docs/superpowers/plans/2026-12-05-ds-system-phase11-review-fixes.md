# DS-System 第十一阶段计划：按 Review 结论修复缺陷

> 本阶段只修阶段十缺陷与测试基座，不新增业务功能，不做二期需求。
> 计划依据：`docs/superpowers/reviews/2026-12-04-phase10-defect-register.md`、
> `docs/superpowers/reviews/2026-12-04-phase10-evidence.md`。

**Goal:** 把阶段十登记的 23 条缺陷逐条修复，并把 E2E 与后端断言强度补到可信水平。

**Spec:** `docs/superpowers/specs/2026-12-02-ds-system-knowledge-base-design.md`

**前置基线:** `v0.8-phase8` 之后，阶段十 Review 完成；后端 281 passed、前端 Vitest 29 passed、E2E 15 passed + 1 skipped。

**阶段出口:** 后端全量 pytest 全绿、前端 Vitest 全绿、E2E 全绿且 0 skipped、阶段十 P0/P1 证据复现结果反转、打 tag `v0.9-phase11`。

---

## 一、执行纪律

1. 每个 Task 先写失败测试，再改实现；禁止改断言或跳过用例迁就实现。
2. 每完成一个 Task 立即提交，提交格式 `<type>(<scope>): TaskN <简述>`。
3. 终端一律 `pwsh`；Python 用 `.venv\Scripts\python.exe`；pytest 串行，禁止并行。
4. 业务库 `ds_system` / `ds_data` 不手工写业务数据；E2E 使用独立库 `ds_system_e2e` / `ds_data_e2e`。
5. 前端反馈统一 `toast / confirm / prompt`，禁止 `window.alert`。
6. 不顺手修范围外问题；发现新问题只登记，不扩大改动。
7. 每个 Task 完成定义：关联证据结果反转、新增测试通过、全量 pytest 通过、前端单测通过、交互相关 E2E 0 skipped、计划复选框回写、`git commit`。

## 二、任务分类

| 类别 | Task | 说明 |
| --- | --- | --- |
| 测试基座 | Task 1 | 先让 E2E 与断言强度可信，否则后续绿灯不可信 |
| 修 bug | Task 2–6 | 权限、数据正确性、契约、错误处理、数据一致性 |
| 体验优化 | Task 7 | 前端权限门控、键盘可达性、窄屏布局 |
| 收尾 | Task 8 | 剩余断言、观察项、文档状态 |

---

## Task 1：测试基座（P10-018 / P10-019 / P10-020 部分）

**类别:** 测试基座

**关联缺陷:**

- P10-018：E2E 审批用例恒被静默跳过。
- P10-019：E2E 在业务库永久残留测试用户与用户组。
- P10-020：后端权限拒绝类用例只断言状态码，7 个用例无断言。

**现象:** E2E 审批用例因申请人继承根分类权限返回 409，被 `test.skip` 吞掉；E2E 连接业务库，`afterAll` 只停用用户不删除；后端权限拒绝用例不校验 `error` 文案。

**根因文件:**

- `frontend/e2e/smoke.spec.js`
- `frontend/playwright.config.js`
- `frontend/vite.config.js`
- `backend/scripts/`（新增 E2E 专用启动与清理脚本）
- `tests/test_access_requests.py`、`tests/test_attachments.py`、`tests/test_nodes_api.py`、`tests/test_table_rows.py` 等

**改动范围:** 仅测试基座与测试辅助脚本，不改业务接口语义。

**验收标准:**

1. E2E 使用独立库 `ds_system_e2e` / `ds_data_e2e`，业务库 `ds_system` / `ds_data` 不新增 E2E 用户、组、节点。
2. 审批用例为申请人单独构造无继承权限的节点，删除 `test.skip` 兜底，改为真实断言：提交 201 → 管理员批准 → 申请人可访问。
3. 连续跑两轮 E2E 后，业务库无新增 `e2e%` 用户与 `E2E组-%` 用户组残留。
4. 权限拒绝类用例补 `error` 文案断言；7 个无断言用例补至少一个业务字段断言。
5. E2E 输出 0 skipped。

**需补测试:**

- `e2e: 无权限用户提交申请 → 管理员批准 → 用户可见`
- `e2e cleanup leaves no e2e users or groups`
- 后端：`test_*_denied_*` 补 `error` 断言；`test_save_attachment_rejects_non_attachment_field` 等补业务字段断言。

**风险:** E2E 改为双进程启动后，端口与库名需固定；首次运行需自动建库建管理员。若端口被占用，Playwright 启动失败，需在计划中固定 5174 / 5002。

**bite-sized 步骤:**

- [x] 新增 `backend/scripts/run_e2e_server.py`：重建 E2E 双库、建表、创建可登录管理员、以 waitress 启动 5002。
- [x] 新增 `backend/scripts/e2e_cleanup.py`：按前缀物理删除 E2E 用户、组成员、用户组、节点与 ACL。
- [x] `frontend/vite.config.js` 支持 `DS_API_TARGET` 环境变量，E2E 指向 5002。
- [x] `frontend/playwright.config.js` 增加 webServer 双进程与 `baseURL=5174`，固定串行。
- [x] `smoke.spec.js` 为审批用例单独建根分类与子分类，删除 `test.skip`。
- [x] `smoke.spec.js` 审批后断言申请人 `GET /api/nodes/{id}` 返回 200 且 `permission=view`。
- [x] `afterAll` 调用清理脚本，并断言业务库无 E2E 残留（通过只读查询脚本）。
- [x] 补后端权限拒绝 `error` 文案断言与 7 个无断言用例的业务字段断言。
- [x] 运行后端全量 pytest、前端 Vitest、E2E 两轮。

---

## Task 2：P0 保密可见性统一门控（P10-001）

**类别:** 修 bug

**关联缺陷:** P10-001 祖先保密 + 子表/子文档单独授权越权。

**现象:** 父分类 `is_confidential=true` 且用户无该分类权限时，只要给其下资料表或文档单独授予 `view`，表详情/行、文档详情/下载/预览、附件、ACL 面板仍返回 200。

**根因文件:**

- `backend/services/tables.py:get_table_meta`
- `backend/services/documents.py:_require`
- `backend/services/attachments.py:_require_edit/_require_view`
- `backend/services/acl_view.py:acl_panel`
- `backend/routes/nodes.py` 节点详情、子节点、ACL 面板
- `backend/services/recycle_bin.py` 批次可见性
- `backend/utils/permissions.py:require_node_permission`

**改动范围:** 新增统一 `assert_node_visible(user, node, include_deleted=False)`；所有节点型入口改为先判“保密祖先是否对该用户可见”，再判有效权限。管理员直接放行。

**验收标准:**

1. 证据 E-001 中四个 200（表详情/行、文档详情、下载、预览）全部变为 404。
2. 表行、表导出、附件列表/下载、文档版本下载/预览、ACL 面板、回收站入口均受同一门控。
3. 树、搜索、受限列表行为不变。
4. 对保密祖先有 `view` 的用户仍可正常访问其子树，不能被误伤。

**需补测试:**

- `test_confidential_ancestor_blocks_table_direct_access`
- `test_confidential_ancestor_blocks_table_rows_and_export`
- `test_confidential_ancestor_blocks_document_download_and_preview`
- `test_confidential_ancestor_blocks_attachment_and_acl_panel`
- `test_confidential_ancestor_with_view_still_allows_subtree`

**风险:** 门控过严会误伤“已获保密祖先 view”的合法用户；必须按“保密祖先逐个判断有效权限”，不能简单“存在保密祖先即 404”。

**bite-sized 步骤:**

- [x] 在 `backend/services/acl.py` 新增 `assert_node_visible`，返回有效权限或抛 404/403。
- [x] `tables.get_table_meta` 改用统一门控。
- [x] `documents._require` 改用统一门控。
- [x] `attachments._require_edit/_require_view` 改用统一门控。
- [x] `acl_view.acl_panel` 与 `nodes` 的 ACL 面板接口改用统一门控。
- [x] `recycle_bin` 批次列表/恢复/彻底删除按 `include_deleted=True` 复用门控。
- [x] `require_node_permission` 改用统一门控。
- [x] 补 5 组测试并跑全量 pytest。

---

## Task 3：P1 数据正确性（P10-003 / P10-009）

**类别:** 修 bug

**关联缺陷:**

- P10-003：整数 0/1 被序列化成布尔，列表与 Excel 导出失真。
- P10-009：含附件字段的表导入必失败，提示“缺少列：附件”。

**根因文件:**

- `backend/services/field_types.py:serialize_value`
- `backend/services/table_rows.py:serialize_field_value`
- `backend/services/table_import.py:_validate_frame`

**改动范围:** 删除 `int -> bool` 猜测；导入缺列计算跳过 `attachment` 字段，附件列出现也不导入。

**验收标准:**

1. 证据 E-003 中列表 `[(False,bool),(True,bool),(2,int)]` 反转为 `[(0,int),(1,int),(2,int)]`。
2. xlsx 单元格 0/1 为数值类型，不是布尔。
3. 含附件字段的表导入只含文本列时成功；缺文本列仍返回 400。
4. 布尔字段仍正确返回 `true/false`。

**需补测试:**

- `test_int_zero_and_one_stay_integer_in_rows`
- `test_int_zero_and_one_export_as_numeric_cells`
- `test_bool_field_still_serializes_boolean`
- `test_import_table_with_attachment_field_ignores_attachment_column`
- `test_import_table_missing_text_column_still_fails`

**风险:** 导出/导入去重共用 `serialize_field_value`，修改后需回归重复行检测与筛选。

**bite-sized 步骤:**

- [x] 先写 0/1 列表与 xlsx 单元格失败测试。
- [x] 删除 `serialize_value` 的 `int in (0,1)` 分支。
- [x] 回归 bool 字段与 decimal/date 序列化。
- [x] 先写附件表导入失败测试。
- [x] `_validate_frame` 缺列计算排除 attachment。
- [x] 补“附件列出现在文件中也不导入”断言。
- [x] 跑全量 pytest。

---

## Task 4：P1 权限与交互（P10-004 / P10-007 / P10-008 / P10-021）

**类别:** 修 bug

**关联缺陷:**

- P10-004：`edit` 用户无法重命名文档，前端仍展示“重命名”。
- P10-007：只读用户在附件面板仍可上传/删除。
- P10-008：普通 `manage` 用户授权面板主体列表为空。
- P10-021：只读用户可直接进入字段设计页。

**根因文件:**

- `backend/services/documents.py:rename_document`
- `backend/services/nodes.py:rename_node`
- `backend/routes/nodes.py`
- `frontend/src/views/TableView.vue`
- `frontend/src/components/AclPanel.vue`
- `frontend/src/views/TableDesigner.vue`
- `frontend/src/api/nodes.js`

**改动范围:**

1. 文档重命名在文档域内按 `edit` 校验后直接更新 `node.name`，不复用要求 `manage` 的 `rename_node`。
2. 附件面板接收 `canEdit`，只读只保留下载。
3. 新增 `GET /api/nodes/{id}/acl/principals`（`manage` 校验，返回精简用户/组），前端改用它。
4. 设计页加载元数据后校验 `manage`，否则 toast + 重定向到表页。

**验收标准:**

1. `edit` 用户 `PUT /api/documents/{id}` 带 `title` 返回 200；改分类/表仍 403。
2. 只读附件面板无上传、无删除，下载仍可用。
3. 普通 `manage` 用户能列出主体并完成授权；`view` 用户调用 principals 返回 403。
4. `view` 用户访问 `/table/:id/design` 被重定向并提示。

**需补测试:**

- `test_edit_user_can_rename_document`
- `test_edit_user_cannot_rename_category_or_table`
- `TableView readonly attachment panel hides upload and delete`
- `test_manage_user_can_list_grant_principals`
- `test_acl_panel_principals_requires_manage`
- `TableDesigner redirects non-manage user`

**风险:** 文档重命名仍要走同级重名规则；不能绕开 `_check_name_conflict`。设计页重定向不能造成无限循环。

**bite-sized 步骤:**

- [x] 先写 `edit` 改名文档 200、改分类/表 403 测试。
- [x] 拆分 `rename_node` 的权限校验与纯改名逻辑，文档调用纯改名。
- [x] 先写只读附件面板无写入口测试。
- [x] TableView 附件面板按 `canEdit` 渲染上传/删除。
- [x] 先写 principals 接口 manage 200 / view 403 测试。
- [x] 实现 principals 接口与前端 API，AclPanel 改调用。
- [x] 先写设计页非 manage 重定向测试。
- [x] TableDesigner 加载后校验权限并重定向。
- [x] 跑后端全量 pytest、前端 Vitest。

---

## Task 5：P2 契约与错误处理（P10-005 / P10-010 / P10-011 / P10-014 / P10-015）

**类别:** 修 bug

**关联缺陷:**

- P10-005：非法分页参数返回 500。
- P10-010：中文下载 ASCII 回退名为空。
- P10-011：响应头重复 `charset=utf-8`。
- P10-014：未捕获异常不可定位。
- P10-015：405 等 HTTP 错误英文文案。

**根因文件:**

- `backend/routes/tables.py`
- `backend/services/notifications.py`
- `backend/services/recycle_bin.py`
- `backend/services/audit.py`
- `backend/routes/audit.py`
- `backend/routes/documents.py`
- `backend/services/table_export.py`
- `backend/errors.py`
- `backend/app.py`
- `backend/utils/http.py`

**改动范围:** 统一 `parse_positive_int`；下载改用 `content_disposition`；mime 只传 `text/csv` / `text/plain`；注册 500 兜底与请求 ID；HTTPException 中文映射。

**验收标准:**

1. `page=abc`、`page=0` 在 rows/notifications/recycle/audit 均返回 400 与中文 `error`。
2. 中文文档/附件下载 `Content-Disposition` 的 ASCII 回退名非空；无扩展名时回退 `download.ext`。
3. CSV 导出与 txt 预览 `Content-Type` 只有一个 `charset=utf-8`。
4. 未捕获异常返回 500、中文通用提示、`X-Request-Id`；日志含 `request_id/user_id/method/path/status/duration_ms`。
5. `PUT /api/auth/login` 返回 405 中文“请求方法不被允许”。

**需补测试:**

- `test_rows_invalid_page_returns_400`
- `test_notifications_invalid_page_returns_400`
- `test_recycle_invalid_page_returns_400`
- `test_audit_invalid_page_returns_400`
- `test_chinese_document_download_ascii_fallback_not_empty`
- `test_chinese_attachment_download_ascii_fallback_not_empty`
- `test_csv_export_content_type_single_charset`
- `test_text_preview_content_type_single_charset`
- `test_unhandled_exception_returns_request_id`
- `test_error_log_contains_user_and_path`
- `test_method_not_allowed_returns_chinese_message`

**风险:** 500 兜底不能吞掉 `ApiError`/`HTTPException`；`X-Request-Id` 不能影响二进制响应；分页统一后前端传空字符串要按默认值处理。

**bite-sized 步骤:**

- [x] 新增 `backend/utils/params.py:parse_positive_int` 并写单测。
- [x] rows/notifications/recycle/audit 全部改走统一解析。
- [x] 写中文下载回退名测试，补 `_ascii_fallback` 空主体回退。
- [x] 文档与附件下载改用 `content_disposition`。
- [x] 写 Content-Type 单 charset 测试并修 mime。
- [x] 写 500 request_id 与日志测试，注册兜底与请求上下文。
- [x] 写 405 中文测试并加状态码映射。
- [x] 跑全量 pytest。

---

## Task 6：P2 数据一致性与审计（P10-012 / P10-013）

**类别:** 修 bug

**关联缺陷:**

- P10-012：彻底删除资料表后附件文件残留。
- P10-013：审批批准未写 ACL 授权审计。

**根因文件:**

- `backend/services/recycle_bin.py:purge_table_nodes`
- `backend/services/attachments.py`
- `backend/services/access_requests.py:review_request`

**改动范围:** 新增 `purge_attachments_for_table(meta)`，彻底删除表时先删文件再删记录；审批批准补 `node.acl.grant` 审计，detail 标记 `source=access_request` 与 `request_id`。

**验收标准:**

1. 含附件的表彻底删除后，附件记录为 0 且磁盘文件不存在。
2. 审批批准后 `audit_logs` 能查到 `node.acl.grant`，detail 含 `source=access_request` 与 `request_id`。
3. 原有 `access_request.review` 审计保留。

**需补测试:**

- `test_purge_table_removes_attachment_files`
- `test_approve_access_request_records_acl_grant_audit`

**风险:** 文件删除失败不能阻断数据库清理；审计写入失败不能阻断审批主流程。

**bite-sized 步骤:**

- [x] 先写彻底删除后文件不存在的失败测试。
- [x] 实现 `purge_attachments_for_table` 并在 `purge_table_nodes` 调用。
- [x] 先写审批后 `node.acl.grant` 审计失败测试。
- [x] `review_request` 批准分支补审计。
- [x] 跑全量 pytest。

---

## Task 7：P2 前端交互与视觉（P10-002 / P10-006 / P10-022 / P10-023 / P10-016 / P10-017）

**类别:** 体验优化

**关联缺陷:**

- P10-002：根分类页普通用户看到“新建分类”。
- P10-006：分类菜单 ESC 不关闭。
- P10-022：只读文档仍显示“新版本”。
- P10-023：设计页类型下拉禁用，无法做无损转换。
- P10-016：390px 用户管理行重叠。
- P10-017：390px 回收站按钮换行。

**根因文件:**

- `frontend/src/views/CategoryView.vue`
- `frontend/src/layouts/AppLayout.vue`
- `frontend/src/components/SideTree.vue`
- `frontend/src/views/DocumentView.vue`
- `frontend/src/views/TableDesigner.vue`
- `frontend/src/views/AdminUsersView.vue`
- `frontend/src/views/RecycleBinView.vue`

**改动范围:** 前端权限显隐、菜单键盘交互、文档按钮门控、类型无损转换、窄屏布局。

**验收标准:**

1. 非管理员根页无“新建分类”，侧栏“+ 新建”隐藏；管理员正常。
2. 分类菜单打开聚焦首项，ESC 关闭并归还焦点。
3. 只读文档无“新版本”按钮。
4. 已有字段可选无损目标类型；有损目标置灰并提示“新建字段后迁移”；保存提交 `field_type`。
5. 390px 用户管理行两行网格，用户名/角色/邮箱可读，操作按钮常显。
6. 390px 回收站按钮单行，批次卡纵向排列。

**需补测试:**

- `CategoryView root hides create button for non-admin`
- `AppLayout sidebar create-root hidden for non-admin`
- `CategoryView more menu closes on Escape and restores focus`
- `DocumentView readonly hides upload version button`
- `TableDesigner allows lossless type change`
- `TableDesigner blocks lossy type change`
- `AdminUsersView 390px row keeps username and role readable`
- `RecycleBinView 390px action buttons stay single line`

**风险:** 根页权限不能再用硬编码 `manage`；菜单焦点管理不能影响外部点击关闭；类型下拉必须与后端 `SAFE_TRANSITIONS` 一致。

**bite-sized 步骤:**

- [x] 根页改用 auth store 角色判断，侧栏同步。
- [x] 分类菜单加 ESC、首项聚焦、焦点归还。
- [x] 文档“新版本”加 `v-if="canEdit"`。
- [x] 设计页类型选项按无损转换生成，有损置灰。
- [x] 用户管理行加 767px 两行网格。
- [x] 回收站按钮 `white-space: nowrap`，窄屏纵向排列。
- [x] 补前端 Vitest，跑 `npm run test:unit`。

---

## Task 8：P3 收尾（P10-020 剩余 / O-003 / O-004）

**类别:** 收尾

**关联缺陷/观察项:**

- P10-020：剩余只断言状态码的用例。
- O-003：阶段九 Task12 未完成项（旧表、搜索分词、通知已读时间、nssm）。
- O-004：旧表清理必须先备份再执行 `cleanup_legacy --yes`。

**改动范围:** 测试断言、计划文档、旧表清理记录；不新增业务功能。

**验收标准:**

1. 后端测试中权限拒绝类用例均断言 `error` 文案；无断言用例为 0。
2. O-003 四项逐条给出“并入阶段十一”或“明确延后”的结论。
3. 旧表清理前生成备份，清理后 `ds_data` 无 `t_089855fa`。
4. `docs/superpowers/plans/README.md` 更新阶段十一状态。

**需补测试:**

- 无新增业务测试；以现有全量 pytest 与 AST 断言强度扫描为准。

**风险:** 旧表清理不可恢复，必须先备份并确认备份文件存在；搜索分词、通知已读时间、nssm 属于二期/运维，不能在本阶段硬塞。

**bite-sized 步骤:**

- [x] 扫描剩余 status-only / no-assert 用例并逐条补断言（扫描结果 0）。
- [x] 写 O-003 结论表：旧表清理本阶段做；搜索分词、通知已读时间、nssm 延后并注明原因。
- [x] 执行 `backend.scripts.backup_cli` 生成备份（`ds_backup_20261204_122043.zip`）。
- [x] 执行 `backend.scripts.cleanup_legacy --yes`，删除 `ds_data.t_089855fa`。
- [x] 更新 `docs/superpowers/plans/README.md` 阶段十一状态。
- [x] 跑全量 pytest、前端 Vitest、E2E。

---

## 三、执行顺序

```text
Task1 测试基座
  → Task2 P0 保密门控
    → Task3 数据正确性
      → Task4 权限与交互
        → Task5 契约与错误处理
          → Task6 数据一致性与审计
            → Task7 前端交互与视觉
              → Task8 收尾
```

Task1 必须先做，否则后续 E2E 绿灯不可信。Task2 是 P0，必须在任何前端体验优化前完成。

## 四、最终验收

- [x] 后端全量 pytest 全绿（314 passed）。
- [x] 前端 Vitest 全绿（37 passed）。
- [x] E2E 全绿且 0 skipped，连续两轮业务库无 E2E 用户/组新增残留。
- [x] 阶段十 evidence 中 P0/P1 缺陷逐条复核通过，E-001/E-003/E-004/E-007/E-008/E-011/E-031 结果反转。
- [x] 67 接口 × 8 角色矩阵无“未确认”格，证据见 `docs/superpowers/reviews/2026-12-05-phase11-permission-matrix.md`。
- [x] 阶段十一计划全部勾选，打 tag `v0.9-phase11`。

## 五、遗留与延后

| 项 | 结论 | 原因 |
| --- | --- | --- |
| 搜索分词与权重 | 延后至二期 | 规格明确一期用 `LIKE`，不引入分词 |
| 通知已读时间 | 延后至二期 | 当前只有 `is_read`，新增字段属于功能扩展 |
| nssm 服务注册 | 延后至部署验收 | 需要目标机管理员权限，非代码缺陷 |
| 移动端 44px 触控区 | 观察项 O-002，延后 | 本阶段只修 390px 重叠与换行 |
| 移动端适配整体 | 明确不做 | 本系统无移动端使用场景，仅保留窄窗口可用性修复 |
