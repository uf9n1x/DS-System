# 阶段十深度 Review 缺陷登记表

- 日期：2026-12-04
- 范围：一期至九期全量 Review（R1–R8）
- 基线：`git status` 干净；后端 281 passed；前端 Vitest 29 passed；E2E 15 passed
- 约束：本轮只读，未修改 `backend/`、`frontend/`、`tests/`

## 基线记录

| 项目 | 命令 | 结果 |
| --- | --- | --- |
| 工作区 | `git status --porcelain=v1` | 空，干净 |
| 后端 | `.\.venv\Scripts\python.exe -m pytest -q` | 281 passed in 113.14s |
| 前端单测 | `npm run test:unit` | 29 passed（10 文件） |
| E2E | `$env:DS_ADMIN_PASSWORD=***; npx playwright test` | 15 passed，0 failed，1 skipped |

## 缺陷清单

| ID | 级别 | 模块 | 标题 | 证据 |
| --- | --- | --- | --- | --- |
| P10-001 | P0 | acl | 祖先保密节点下的资料表/文档可被单独授权后直接读取 | 证据 E-001 |
| P10-002 | P2 | frontend | 根分类页硬编码 `manage`，普通用户看到“新建分类”按钮且点击必 403 | 证据 E-002 |
| P10-003 | P1 | table | 整数列的值 0 与 1 被序列化成 `false`/`true`，列表与 Excel 导出均失真 | 证据 E-003 |
| P10-004 | P1 | doc | `edit` 权限用户无法重命名文档，但前端仍展示“重命名”菜单 | 证据 E-004 |
| P10-005 | P2 | table | 非法 `page`/`page_size` 查询参数返回 500 而非 400 | 证据 E-005 |
| P10-006 | P2 | frontend | 分类页“更多”菜单按 ESC 不关闭，只能点击外部 | 证据 E-006 |
| P10-007 | P1 | table | 只读用户在附件面板仍看到“上传附件/删除”，点击后 403 | 证据 E-007 |
| P10-008 | P1 | acl | 普通 `manage` 用户打开授权面板时因调用管理员接口而主体列表为空，无法授权 | 证据 E-008 |
| P10-009 | P1 | table | 含附件字段的资料表导入必然失败，提示“缺少列：附件” | 证据 E-011 |
| P10-010 | P2 | doc | 中文文件名下载的 ASCII 回退名为空（`.txt`、`.pdf`），仅 RFC 5987 生效 | 证据 E-012 |
| P10-011 | P3 | table | 导出/预览响应头出现重复 `charset=utf-8` | 证据 E-013 |
| P10-012 | P2 | table | 彻底删除资料表后附件记录被删但磁盘文件残留 | 证据 E-015 |
| P10-013 | P2 | ops | 审批批准访问申请时未单独记录 ACL 授权审计，审计链路缺一环 | 证据 E-016 |
| P10-014 | P2 | ops | 未捕获异常返回英文通用 500，日志无请求 ID/用户/耗时，线上难以定位 | 证据 E-018 |
| P10-015 | P3 | ops | 405 等 HTTP 错误直接暴露 Werkzeug 英文描述 | 证据 E-019 |
| P10-016 | P2 | frontend | 390px 下用户管理行内容区宽度为 0，用户名与角色文字重叠 | 证据 E-022 |
| P10-017 | P3 | frontend | 390px 下回收站“恢复/彻底删除”按钮文字被挤成两行 | 证据 E-023 |
| P10-018 | P2 | ops | E2E 审批用例因继承权限恒被静默跳过，实际未验证审批链路 | 证据 E-025 |
| P10-019 | P2 | ops | E2E 每轮在业务库永久残留停用用户与用户组 | 证据 E-026 |
| P10-020 | P3 | ops | 后端 51 个用例只断言状态码或无断言，关键分支缺少响应体校验 | 证据 E-027 |
| P10-021 | P1 | frontend | 只读用户直接访问 `/table/:id/design` 会进入字段设计页，点击保存才 403 | 证据 E-031 |
| P10-022 | P2 | doc | 只读文档页仍显示“新版本”按钮，点击后静默无反应 | 证据 E-032 |
| P10-023 | P2 | frontend | 字段设计页类型下拉把已有字段禁用，但“改类型”能力实际存在，界面自相矛盾 | 证据 E-033 |

## 汇总

- 缺陷总数：**23**
- 优先级分布：**P0 × 1 / P1 × 6 / P2 × 12 / P3 × 4**
- 模块分布：`table` × 6、`frontend` × 6、`ops` × 6、`doc` × 3、`acl` × 2
- 已修复项复核：`e96549a` 中文导出文件名、`239e669` 只读空菜单均通过，未计入上述 23 条。
- 观察项：5 条（O-001 至 O-005），不计入缺陷编号。

### 分任务统计

| 任务 | 检查范围 | 验证方法 | 发现（P0/P1/P2/P3） | 证据位置 |
| --- | --- | --- | --- | --- |
| R1 | 63 接口 × 8 角色、前端权限判断、保密祖先、授权边界 | 独立探测库 + Flask test client；浏览器桩走查 | 1 / 0 / 1 / 0（P10-001、P10-002） | E-001、E-002、E-029、E-031 |
| R2 | `frontend/src/api/*` 与后端入参/响应、分页、类型、错误结构 | 独立探测库逐接口断言 + xlsx 单元格类型检查 | 0 / 2 / 2 / 0（P10-003 至 P10-005） | E-003、E-004、E-005 |
| R3 | 菜单、按钮、异步动作、弹窗、列表四态、表单 | Playwright 真实浏览器 + 接口桩 | 0 / 2 / 1 / 0（P10-006 至 P10-008） | E-006 至 E-010 |
| R4 | 文档下载/预览、导出三格式、导入、附件、白名单 | 生成真实 txt/md/pdf/docx/png/xlsx；检查响应头与 zip 内容 | 0 / 1 / 1 / 1（P10-009 至 P10-011） | E-011 至 E-014 |
| R5 | DDL 注释、模型对应、软删除、审计、计数缓存 | information_schema 只读查询 + 恢复/彻底删除链路 | 0 / 0 / 2 / 0（P10-012、P10-013） | E-015 至 E-017 |
| R6 | 错误处理、日志、会话、空值边界 | 401/405/500 触发 + 日志检查 | 0 / 0 / 1 / 1（P10-014、P10-015） | E-018 至 E-021 |
| R7 | 四档宽度、溢出、点击区域、文案与动效 | 15 页 × 4 档截图 + DOM 矩形量化 | 0 / 0 / 1 / 1（P10-016、P10-017） | E-022 至 E-024 |
| R8 | 后端断言强度、前端单测、E2E 跳过与清理、覆盖缺口 | AST 扫描 + 业务库只读查询 + 审批复现 | 0 / 0 / 2 / 1（P10-018 至 P10-020） | E-025 至 E-028 |
| 补充 | 前端 15 页 × 8 角色；设计页与文档页权限门控 | 浏览器桩走查 + 代码核对 | 0 / 1 / 2 / 0（P10-021 至 P10-023） | E-031 至 E-033 |

### P10-001 祖先保密节点下的资料表/文档可被单独授权后直接读取

| 字段 | 内容 |
| --- | --- |
| 级别 | P0（越权，保密约束失效） |
| 模块 | acl / table / doc |
| 现象 | 父分类 `is_confidential=true` 且用户无该分类权限时，只要给其下某个资料表或文档单独授予 `view`，`/api/tables/<id>`、`/api/tables/<id>/rows`、`/api/documents/<id>`、下载与预览接口均返回 200 和真实内容；树、搜索、受限列表却按规则隐藏。 |
| 复现步骤 | 1. 管理员建根分类 A，标记保密；2. 在 A 下建资料表 T（写入“绝密行”）和文档 D（正文“绝密正文”）；3. 给普通用户 ro 仅授予 T 节点和 D 节点 `view`，不授予 A；4. 用 ro 登录调用 `GET /api/tables/{T}/rows`、`GET /api/documents/{D}`、`GET /api/documents/{D}/versions/{v}/download`、`GET /api/documents/{D}/versions/{v}/preview`。 |
| 期望 | 按规格 4.3 与计划 R1 口径，祖先保密时整棵子树对无权限用户不可见；上述接口应返回 404，且不暴露内容。 |
| 实际 | 四个接口均返回 200，`rows` 含“绝密行”，文档详情含“绝密正文”，下载与预览直接返回文件。 |
| 根因 | `backend/services/tables.py:get_table_meta` 与 `backend/services/documents.py:_require` 只判断 `effective_permission`，仅在权限为空时调用 `is_hidden_by_confidential`；用户对子节点有直接授权时权限非空，保密祖先校验被跳过。`backend/utils/permissions.py` 与 `backend/routes/tables.py`、`backend/routes/documents.py` 同样缺少“先判祖先保密”的前置门控。 |
| 影响面 | 所有“保密分类 + 子节点单独授权”的组合；只读、可编辑、可管理普通用户均可读到本应完全不可见的表/文档；搜索与树仍隐藏，造成“看不见但能直接访问”的严重不一致。 |
| 建议修复 | 抽出统一的 `assert_node_visible(user, node)`：管理员直接放行；非管理员先判断 `confidential_ancestor_ids([node])`，命中即 404；再判断有效权限。表、文档、附件、版本下载/预览、ACL 面板、回收站等所有节点型入口统一调用。 |
| 需补测试 | `test_confidential_ancestor_blocks_table_direct_access`、`test_confidential_ancestor_blocks_document_download_and_preview`、`test_confidential_ancestor_blocks_attachment_and_acl_panel` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-001 |

### P10-002 根分类页硬编码 `manage`，普通用户看到“新建分类”按钮且点击必 403

| 字段 | 内容 |
| --- | --- |
| 级别 | P2（交互误导，功能必然失败） |
| 模块 | frontend / node |
| 现象 | 任意普通用户进入 `/category/root` 都看到“新建分类”主按钮，点击输入名称后提交，后端返回 403“只有管理员可以创建根分类”，前端仅弹错误 toast。 |
| 复现步骤 | 1. 用仅有某个分类 `view` 的普通用户登录；2. 进入“全部资料”根页；3. 点击“新建分类”，输入任意名称并确定。 |
| 期望 | 非管理员不应看到根层“新建分类”入口；侧栏“+ 新建”同理。 |
| 实际 | 根页主按钮与侧栏“+ 新建”均展示，提交后 403。 |
| 根因 | `frontend/src/views/CategoryView.vue` 的 `load()` 在 `nodeId === 'root'` 时把节点硬编码为 `permission: 'manage'`，使 `isRoot` 分支无条件渲染按钮；`frontend/src/layouts/AppLayout.vue` 的侧栏新建入口未按角色过滤。 |
| 影响面 | 所有非管理员用户；首次使用即遇到“看起来能建、点了必失败”。 |
| 建议修复 | 根页不要伪造 `manage`；由 auth store 的 `user.role === 'admin'` 控制根层新建入口，侧栏 `+ 新建` 同样按角色显隐。 |
| 需补测试 | `CategoryView root hides create button for non-admin`、`AppLayout sidebar create-root hidden for non-admin` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-002 |

### P10-003 整数列的值 0 与 1 被序列化成 `false`/`true`

| 字段 | 内容 |
| --- | --- |
| 级别 | P1（核心数据展示与导出失真） |
| 模块 | table / frontend |
| 现象 | `int` 字段值为 0 或 1 时，行列表接口返回布尔，前端表格显示“—”（`boolLabel` 只认严格 true/false 之外的值），xlsx 导出单元格类型为布尔而非数字。 |
| 复现步骤 | 1. 建表含 `int` 字段“数量”；2. 依次新增值为 0、1、2 的三行；3. 调用 `GET /api/tables/{id}/rows`；4. 调用 `GET /api/tables/{id}/export?format=xlsx` 并用 openpyxl 读取 A 列。 |
| 期望 | 列表与导出均保持整数 0、1、2，单元格为数值类型。 |
| 实际 | 列表返回 `[(False, bool), (True, bool), (2, int)]`；xlsx 单元格 `[(False, bool, 'b'), (True, bool, 'b'), (2, int, 'n')]`。 |
| 根因 | `backend/services/field_types.py:serialize_value` 对任意 `int in (0, 1)` 一律 `return bool(value)`，没有结合字段类型；`backend/services/table_rows.py:serialize_field_value` 仅在 `bool` 字段提前返回，整数列落入该分支；导出复用同一序列化结果。 |
| 影响面 | 所有含 `int` 字段的表；数量、序号、计数等常见业务值 0/1 会显示为空或真假；导出给业务方的 Excel 数字列变成布尔。 |
| 建议修复 | 删除 `serialize_value` 中的 `int -> bool` 猜测；布尔转换只在字段类型为 `bool` 时由 `serialize_field_value` 处理，整数一律保持 int。 |
| 需补测试 | `test_int_zero_and_one_stay_integer_in_rows`、`test_int_zero_and_one_export_as_numeric_cells` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-003 |

### P10-004 `edit` 权限用户无法重命名文档，但前端仍展示“重命名”菜单

| 字段 | 内容 |
| --- | --- |
| 级别 | P1（规格承诺的核心操作对编辑者不可用） |
| 模块 | doc / frontend |
| 现象 | 规格 4.2 与 6.2 规定 `edit` 可“重命名文档”；实际 `edit` 用户调用 `PUT /api/documents/{id}` 携带 `title` 返回 403，只有 `description` 能改。前端 `canEdit` 为真时展示“重命名”，点击必失败。 |
| 复现步骤 | 1. 给普通用户 ed 授予分类 `edit`；2. 在该分类建文档；3. 用 ed 调用 `PUT /api/documents/{id}`，body `{"title":"新标题"}`。 |
| 期望 | 200，标题更新。 |
| 实际 | 403 `{"error":"没有重命名该节点的权限"}`；同一请求只改 `description` 则 200。 |
| 根因 | `backend/services/documents.py:rename_document` 先按 `edit` 取到文档，随后调用 `backend/services/nodes.py:rename_node`，后者再次要求 `manage`，把 `edit` 挡掉。前端 `frontend/src/views/DocumentView.vue` 的 `canEdit` 包含 `edit`，菜单按此渲染。 |
| 影响面 | 所有仅有 `edit` 的文档协作者；前端表现为“菜单可见、点击 403”。 |
| 建议修复 | 文档重命名改为文档域内校验 `edit` 后直接更新 `node.name`（仍走同级重名规则），不要复用要求 `manage` 的 `rename_node`；或为 `rename_node` 增加所需权限参数，分类/表仍用 `manage`。 |
| 需补测试 | `test_edit_user_can_rename_document`、`test_edit_user_cannot_rename_category_or_table` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-004 |

### P10-005 非法 `page`/`page_size` 查询参数返回 500

| 字段 | 内容 |
| --- | --- |
| 级别 | P2（错误路径不稳定，前端只能显示通用错误） |
| 模块 | table / ops |
| 现象 | `GET /api/tables/{id}/rows?page=abc`、`/api/notifications?page=abc`、`/api/recycle-bin?page=abc` 均返回 500 与 Flask 默认 HTML/通用 JSON，而不是 400 参数错误。 |
| 复现步骤 | 1. 管理员登录；2. 请求 `GET /api/tables/{id}/rows?page=abc`；3. 对通知、回收站重复。 |
| 期望 | 400，返回 `{"error": "page 必须为整数"}` 一类可展示文案。 |
| 实际 | 500，`{"error":"The server encountered an internal error ..."}`；服务端堆栈 `ValueError: invalid literal for int() with base 10: 'abc'`。 |
| 根因 | `backend/routes/tables.py:189`、`backend/services/recycle_bin.py:131`、`backend/services/notifications.py:list_notifications`、`backend/services/audit.py:query_audit_logs` 直接 `int(...)`，未捕获 `ValueError`；全局错误处理只覆盖 `ApiError` 与 `HTTPException`。 |
| 影响面 | 手工改 URL、旧书签、脚本探测均会触发 500；日志被无意义堆栈污染，前端无法给出可操作提示。 |
| 建议修复 | 增加统一的 `parse_positive_int(value, name, default, maximum)` 工具，所有分页参数改走它并抛 `ApiError(400)`；同时给全局 500 增加结构化 JSON 与请求上下文日志。 |
| 需补测试 | `test_rows_invalid_page_returns_400`、`test_notifications_invalid_page_returns_400`、`test_recycle_invalid_page_returns_400` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-005 |

### P10-006 分类页“更多”菜单按 ESC 不关闭

| 字段 | 内容 |
| --- | --- |
| 级别 | P2（键盘可达性受损） |
| 模块 | frontend |
| 现象 | 打开分类页“更多”菜单后按 ESC，菜单仍保持展开；只有点击菜单外部才关闭。文档页与表页菜单有 `@keydown.esc`，分类页没有。 |
| 复现步骤 | 1. 以任意用户进入一个分类页（含管理权限）；2. 点击“更多”；3. 按 ESC。 |
| 期望 | 菜单关闭，焦点回到“更多”按钮。 |
| 实际 | 菜单保持展开。 |
| 根因 | `frontend/src/views/CategoryView.vue` 的菜单容器只绑定了外部点击关闭，未绑定 `@keydown.esc`，也没有在菜单打开时把焦点移入。 |
| 影响面 | 键盘用户与习惯 ESC 的用户；与文档页/表页交互不一致。 |
| 建议修复 | 菜单容器增加 `@keydown.esc="moreOpen = false"`，打开时聚焦首个 `role=menuitem`，关闭后归还焦点；与 `TopBar.vue` 的用户菜单保持一致。 |
| 需补测试 | `CategoryView more menu closes on Escape and restores focus` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-006 |

### P10-007 只读用户在附件面板仍可上传/删除

| 字段 | 内容 |
| --- | --- |
| 级别 | P1（只读角色的写入口未关闭，必然 403） |
| 模块 | table / frontend |
| 现象 | `view` 权限用户打开附件面板后，仍能看到“上传附件”和每个附件的“删除”，点击上传会弹出文件选择器，提交后后端返回 403。 |
| 复现步骤 | 1. 以 `view` 用户打开资料表；2. 点击附件字段“N 个”；3. 观察面板按钮；4. 点击“上传附件”选择文件。 |
| 期望 | 只读用户只能下载；上传与删除入口隐藏或禁用。 |
| 实际 | 上传、删除均可见且可点击，上传触发文件选择器，随后 403。 |
| 根因 | `frontend/src/views/TableView.vue` 的附件面板模板没有使用 `canEdit` 控制 `attachment-panel__remove` 与 `attachment-panel__upload`；`DataTable.vue` 的附件按钮对只读用户也开放面板。 |
| 影响面 | 所有只读用户；误以为可编辑，产生无意义失败请求与审计噪声。 |
| 建议修复 | 附件面板接收 `canEdit`，仅 `edit/manage` 渲染上传与删除；只读时保留下载与空态文案。 |
| 需补测试 | `TableView readonly attachment panel hides upload and delete` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-007 |

### P10-008 普通 `manage` 用户授权面板主体列表为空

| 字段 | 内容 |
| --- | --- |
| 级别 | P1（非管理员无法完成授权，规格 4.2 的核心能力缺失） |
| 模块 | acl / frontend |
| 现象 | 普通用户被授予某分类 `manage` 后打开“授权”面板，面板能显示，但“新增授权”的用户/组下拉为空；`/api/admin/users` 与 `/api/admin/groups` 对非管理员返回 403。 |
| 实际接口输出（接口桩 + 真实后端权限规则一致）：`admin/users` 403“只有管理员可以管理用户”，`admin/groups` 403“只有管理员可以管理用户组”。 |
| 复现步骤 | 1. 管理员给普通用户 mgr 授予分类 `manage`；2. 用 mgr 登录打开该分类；3. 点“更多 → 授权”；4. 展开“选择对象”。 |
| 期望 | 可授范围内能选择用户与用户组并授权。 |
| 实际 | 下拉只有“选择对象”，无法授权；控制台有两条 403。 |
| 根因 | `frontend/src/components/AclPanel.vue:load()` 直接调用 `adminApi.users()` / `adminApi.groups()`，这两个接口在 `backend/routes/admin_users.py:_require_admin` 与 `backend/routes/admin_groups.py:_require_admin` 中硬性要求管理员。缺少“可授权主体”只读接口。 |
| 影响面 | 所有非管理员 `manage` 用户；规格 4.2“manage 可给他人授权”实际不可用。 |
| 建议修复 | 新增 `GET /api/nodes/{id}/acl/principals`（按 manage 校验，返回精简用户/组列表），前端改用该接口；或放宽 `admin/users`、`admin/groups` 的只读分支，但需避免泄露邮箱等管理字段。 |
| 需补测试 | `test_manage_user_can_list_grant_principals`、`test_acl_panel_principals_requires_manage` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-008 |

### P10-009 含附件字段的资料表导入必然失败

| 字段 | 内容 |
| --- | --- |
| 级别 | P1（主流程中断：附件表无法批量导入） |
| 模块 | table |
| 现象 | 表里只要有一个 `attachment` 字段，导入 xlsx/csv 时即返回 400“缺少列：附件”，即使文件只包含业务文本列。 |
| 复现步骤 | 1. 建表：字段“姓名”(text) + “附件”(attachment)；2. 上传只含“姓名”列的 xlsx 到 `POST /api/tables/{id}/rows/import`。 |
| 期望 | 按规格 5.7“附件字段不参与导入”，忽略附件列并正常导入。 |
| 实际 | 400 `{"error":"缺少列：附件"}`，一行未写入。 |
| 根因 | `backend/services/table_import.py:_validate_frame` 用 `missing = [field['display_name'] for field in fields if field['display_name'] not in headers]` 计算缺列，未排除 `field_type == 'attachment'`。 |
| 影响面 | 所有带附件字段的表；这是常见设计（证明材料、扫描件），导致导入功能对这类表完全不可用。 |
| 建议修复 | 计算缺列时跳过附件字段；附件列若出现在文件中也不导入，保持“附件字段不参与导入”的规格。 |
| 需补测试 | `test_import_table_with_attachment_field_ignores_attachment_column`、`test_import_table_missing_text_column_still_fails` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-011 |

### P10-010 中文文件名的 ASCII 回退名为空

| 字段 | 内容 |
| --- | --- |
| 级别 | P2（老旧客户端/部分下载器文件名退化） |
| 模块 | doc / table |
| 现象 | 下载 `中文说明.txt` 时响应头为 `attachment; filename=".txt"; filename*=UTF-8''%E4%B8%AD...`，ASCII 回退名只剩扩展名；导出中文表名同理为 `"_____-20261204.xlsx"`。 |
| 复现步骤 | 1. 上传中文名文档；2. 请求 `GET /api/documents/{id}/versions/{v}/download`；3. 查看 `Content-Disposition`。 |
| 期望 | 回退名至少为 `download.txt` 或音译/序号，不应是空主体。 |
| 实际 | `filename=".txt"`。 |
| 根因 | `backend/routes/documents.py:download_version`、`tables.py:download_attachment_endpoint` 直接 `send_file(download_name=version.filename)`，由 Werkzeug 生成头部；Werkzeug 的 ASCII 回退会丢弃全部非 ASCII 字符，只剩扩展名，未复用已修好的 `backend/utils/http.py:content_disposition`。 |
| 影响面 | 仅影响不支持 RFC 5987 的客户端；现代浏览器优先 `filename*`，但命令行/旧版下载器会得到 `.txt`。 |
| 建议修复 | 文档下载与附件下载改用 `content_disposition(version.filename)` 显式设置头；`_ascii_fallback` 在结果去扩展名后为空时回退为 `download` + 原扩展名。 |
| 需补测试 | `test_chinese_document_download_ascii_fallback_not_empty`、`test_chinese_export_ascii_fallback_not_empty` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-012 |

### P10-011 响应头重复 `charset=utf-8`

| 字段 | 内容 |
| --- | --- |
| 级别 | P3（规范性/一致性） |
| 模块 | table / doc |
| 现象 | CSV 导出与 txt/md 预览的 `Content-Type` 为 `text/csv; charset=utf-8; charset=utf-8`、`text/plain; charset=utf-8; charset=utf-8`。 |
| 复现步骤 | 1. 导出 csv；2. 预览 txt；3. 查看响应头。 |
| 期望 | 单个 charset。 |
| 实际 | 重复两次。 |
| 根因 | `backend/services/table_export.py` 返回的 mime 已含 `charset=utf-8`，`Response(mimetype=...)` 又追加一次；文档预览同理使用 `mimetype='text/plain; charset=utf-8'`。 |
| 影响面 | 解析器通常容忍；属于头部不规范，可能影响严格客户端。 |
| 建议修复 | mime 只传 `text/csv` / `text/plain`，由 Flask 统一追加 charset，或直接设置 `Content-Type`。 |
| 需补测试 | `test_csv_export_content_type_single_charset`、`test_text_preview_content_type_single_charset` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-013 |

### P10-012 彻底删除资料表后附件文件残留

| 字段 | 内容 |
| --- | --- |
| 级别 | P2（存储泄漏，与“附件跟随删除”规格不符） |
| 模块 | table / ops |
| 现象 | 删除含附件的资料表并彻底删除后，`attachments` 记录为 0，但 `backend/uploads/attachments/<table_id>/...` 下的物理文件仍在。 |
| 复现步骤 | 1. 建含附件字段的表并上传一个附件；2. 删除表节点；3. 在回收站彻底删除；4. 检查附件磁盘路径。 |
| 期望 | 记录与文件一并删除。 |
| 实际 | `purge_db.attachment_rows = 0`，`purge.file_exists_after = true`。 |
| 根因 | `backend/services/recycle_bin.py:purge_table_nodes` 只执行 `Attachment.query.filter_by(table_meta_id=...).delete(...)` 与 `drop_physical_table`，未调用 `attachments._remove_file` / `purge_row_attachments`，文件系统无级联。 |
| 影响面 | 长期使用后磁盘持续增长；敏感附件“已删”但仍可从磁盘恢复。 |
| 建议修复 | 彻底删除前按 `table_meta_id` 遍历附件并删除文件，再删记录；或封装 `purge_attachments_for_table(meta)` 供行删除、表删除、定时清理共用。 |
| 需补测试 | `test_purge_table_removes_attachment_files` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-015 |

### P10-013 审批批准时未单独记录 ACL 授权审计

| 字段 | 内容 |
| --- | --- |
| 级别 | P2（审计可追溯性缺口） |
| 模块 | ops / acl |
| 现象 | 管理员批准访问申请后，只产生 `access_request.review` 一条审计；实际新增的 `node_acl` 没有 `node.acl.grant` 记录，按节点反查授权来源时缺失。 |
| 复现步骤 | 1. 普通用户提交访问申请；2. 管理员批准；3. 查询 `audit_logs` 中 `action='node.acl.grant'` 与 `target_id=该节点`。 |
| 期望 | 审批产生的授权也应有可检索的授权审计（可标注来源为审批）。 |
| 实际 | 只有 `access_request.review`，无 `node.acl.grant`。 |
| 根因 | `backend/services/access_requests.py:review_request` 直接写入 `NodeAcl`，未调用 `record_audit`；审计只在路由层记录审批动作。 |
| 影响面 | 规格 8.2 要求“授权变更”入审计；按节点追授权历史时无法区分手工授权与审批授权。 |
| 建议修复 | 批准分支写入 ACL 后补一条 `node.acl.grant`，detail 标记 `source='access_request'` 与 `request_id`；或让审计查询支持从 `access_request.review` 关联。 |
| 需补测试 | `test_approve_access_request_records_acl_grant_audit` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-016 |

### P10-014 未捕获异常缺少可定位上下文

| 字段 | 内容 |
| --- | --- |
| 级别 | P2（可观测性不足） |
| 模块 | ops |
| 现象 | 触发未捕获异常（如非法分页）时，响应为英文通用 500；日志只有 Flask 默认堆栈，没有请求 ID、用户 ID、路径耗时；响应也没有 `X-Request-Id`。 |
| 复现步骤 | 1. 登录后请求 `GET /api/tables/1/rows?page=abc`；2. 查看响应体与 `logs/app.log`。 |
| 期望 | 500 返回中文通用提示 + 可复制的请求 ID；日志按请求 ID 可检索到用户、路径、耗时与堆栈。 |
| 实际 | `{"error":"The server encountered an internal error ..."}`，`has_request_id=false`；日志为 `backend.app - ERROR - Exception on /api/tables/1/rows [GET]` + 堆栈。 |
| 根因 | `backend/errors.py` 只注册 `ApiError` 与 `HTTPException`，未注册 `Exception` 兜底；`backend/logging_config.py` 的格式仅 `时间 - 名称 - 级别 - 消息`，无请求维度字段。 |
| 影响面 | 所有未预期异常；用户无法提供有效报错编号，运维只能靠时间点大海捞针。 |
| 建议修复 | 注册 500 兜底处理器：生成 `request_id`，写结构化日志（user_id、method、path、status、duration_ms、request_id），响应头返回 `X-Request-Id`；生产环境隐藏堆栈。 |
| 需补测试 | `test_unhandled_exception_returns_request_id`、`test_error_log_contains_user_and_path` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-018 |

### P10-015 405 等 HTTP 错误暴露英文描述

| 字段 | 内容 |
| --- | --- |
| 级别 | P3（文案一致性） |
| 模块 | ops / frontend |
| 现象 | `PUT /api/auth/login` 返回 405 `{"error":"The method is not allowed for the requested URL."}`，与全站中文文案不一致。 |
| 复现步骤 | 用 PUT 请求 `/api/auth/login`。 |
| 期望 | 中文提示，如“请求方法不被允许”。 |
| 实际 | Werkzeug 英文 `description` 原样返回。 |
| 根因 | `backend/errors.py:handle_http_error` 直接使用 `error.description`，未按状态码映射中文文案。 |
| 影响面 | 405/413/415 等框架级错误；一般用户很少触发，但会出现在错误页与 toast。 |
| 建议修复 | 维护 `{404: '接口不存在', 405: '请求方法不被允许', 413: '文件超过大小限制', ...}` 映射，未知状态码回退通用中文。 |
| 需补测试 | `test_method_not_allowed_returns_chinese_message` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-019 |

### P10-016 窄屏用户管理行内容重叠

| 字段 | 内容 |
| --- | --- |
| 级别 | P2（390px 下信息不可读） |
| 模块 | frontend |
| 现象 | 390px 宽度打开“用户管理”，用户名（如 `admin`）与角色文字（“管理员/普通用户”）互相叠在一起，邮箱被挤没；行内 `.user-row__main` 计算宽度为 0。 |
| 复现步骤 | 1. 视口设为 390×900；2. 管理员进入 `/admin/users`；3. 观察用户行。 |
| 期望 | 窄屏下头像、用户名、状态、操作分行或换行排列，文字可读。 |
| 实际 | `.user-row__main` 宽 0，`.user-row__role` 左移到 88px 与用户名重叠；`.user-row__actions` 固定 150px 且默认 `opacity: 0`。 |
| 根因 | `frontend/src/views/AdminUsersView.vue` 的 `.user-row` 使用单行 flex，`.user-row__role` 固定 `width: 80px`、`.user-row__actions` 固定 `min-width: 150px`，且没有窄屏断点；`@media (max-width: 767px)` 只处理了标题，未处理行布局。 |
| 影响面 | 手机/窄窗口下的用户审核与停用操作；管理员在移动端无法辨认账号。 |
| 建议修复 | 767px 以下把 `.user-row` 改为两行网格：第一行头像+用户名+状态，第二行邮箱+操作；操作按钮在窄屏常显（不要依赖 hover）。 |
| 需补测试 | `AdminUsersView 390px row keeps username and role readable` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-022 |

### P10-017 窄屏回收站按钮文字换行

| 字段 | 内容 |
| --- | --- |
| 级别 | P3（视觉密度/可读性） |
| 模块 | frontend |
| 现象 | 390px 宽度下回收站批次的“恢复”被拆成“恢/复”、“彻底删除”被拆成“彻底删/除”，按钮高度不齐。 |
| 复现步骤 | 1. 视口 390×900；2. 打开 `/recycle-bin`；3. 观察右侧操作按钮。 |
| 期望 | 按钮文字单行显示，空间不足时改为上下排列或图标化。 |
| 实际 | 文字在 32px 高按钮内换行，视觉拥挤。 |
| 根因 | `frontend/src/views/RecycleBinView.vue` 的 `.batch-card` 为 `justify-content: space-between` 单行布局，按钮无 `white-space: nowrap`，也无窄屏断点。 |
| 影响面 | 窄屏回收站操作；误触风险增加。 |
| 建议修复 | 按钮加 `white-space: nowrap`；767px 以下把 `.batch-card` 改为纵向，操作区右对齐换行。 |
| 需补测试 | `RecycleBinView 390px action buttons stay single line` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-023 |

### P10-018 E2E 审批用例恒被静默跳过

| 字段 | 内容 |
| --- | --- |
| 级别 | P2（测试假绿：审批链路从未被 E2E 覆盖） |
| 模块 | ops / acl |
| 现象 | `frontend/e2e/smoke.spec.js` 的“管理员可审批访问申请”在正常环境总是 `test.skip`，因为申请人已通过根分类继承拥有权限，提交申请返回 409“已拥有该节点的访问权限”。 |
| 复现步骤 | 1. 按 E2E `beforeAll`：给测试用户授予根分类 `view`；2. 用户对子分类 `requestNode` 提交访问申请；3. 观察返回。 |
| 期望 | 申请成功，进入待审列表，E2E 执行批准。 |
| 实际 | 409 `{"error":"已拥有该节点的访问权限，无需申请"}`，用例命中 `test.skip(body.error?.includes('已拥有'))`。 |
| 根因 | `smoke.spec.js:45-139` 给用户授权的是 `state.rootId`（父分类），而 `requestNode` 是其子节点；`effective_permission` 按祖先链继承，用户对子节点已有 `view`。测试数据构造与“无权限才能申请”的语义冲突。 |
| 影响面 | 审批页、批准授权、通知三条链路在 E2E 中完全未验证；报告仍显示“15 passed”，掩盖覆盖缺口。 |
| 建议修复 | 为申请用例单独建一个与已授权根分类无继承关系的节点（如另一个根分类下的子分类），或把用户授权收窄到具体兄弟节点；禁止用 `test.skip` 吞掉业务分支，改为失败。 |
| 需补测试 | `e2e: 无权限用户提交申请 → 管理员批准 → 用户可见` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-025 |

### P10-019 E2E 在业务库永久残留测试数据

| 字段 | 内容 |
| --- | --- |
| 级别 | P2（业务库污染，长期累积） |
| 模块 | ops |
| 现象 | 多轮 E2E 后 `ds_system.users` 中累计 44 个 `e2eusermx*` 停用账号，`user_groups` 中累计 25 个 `E2E组-*`；`afterAll` 只禁用用户、不删除，用户组完全未清理。 |
| 复现步骤 | 1. 连续运行 `npx playwright test`；2. 查询 `SELECT username,status FROM users WHERE username LIKE 'e2e%'` 与 `SELECT name FROM user_groups WHERE name LIKE 'E2E%'`。 |
| 期望 | E2E 结束后业务库无测试残留，或 E2E 使用独立库。 |
| 实际 | 用户保留为 `disabled`，用户组保留；`nodes` 已清理，但账号与组持续增长。 |
| 建议修复 | E2E 指向独立 `ds_system_e2e` / `ds_data_e2e`；若必须用业务库，`afterAll` 物理删除测试用户与用户组（需新增管理员删除接口或测试专用清理脚本）。 |
| 需补测试 | `e2e cleanup leaves no e2e users or groups` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-026 |

### P10-020 后端用例断言强度不足

| 字段 | 内容 |
| --- | --- |
| 级别 | P3（测试有效性，非线上缺陷） |
| 模块 | ops |
| 现象 | 281 个后端用例中，44 个只断言 `status_code`，7 个没有任何 `assert`；合计 51 个（18.1%）无法发现“状态码对但响应体错”的问题。 |
| 复现步骤 | 运行 `%TEMP%\p10_r8_audit.py`（AST 扫描 `tests/test_*.py`）。 |
| 期望 | 关键接口至少断言 `error` 文案或响应关键字段。 |
| 实际 | 例如 `test_grant_acl_without_principal_id_returns_400` 只断言 400，不断言 `error`；`test_save_attachment_rejects_non_attachment_field` 无断言。 |
| 影响面 | 与 P10-003（整数变布尔）、P10-004（edit 改名 403）等问题直接相关：现有用例没有覆盖这些响应体语义。 |
| 建议修复 | 优先给权限拒绝类用例补 `error` 文案断言；给“无断言”用例补至少一个业务字段断言；新增用例按 R1–R7 缺口清单补齐。 |
| 需补测试 | 见下方“测试缺口清单” |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-027 |

### P10-021 只读用户可直接进入字段设计页

| 字段 | 内容 |
| --- | --- |
| 级别 | P1（前端门控缺失，破坏只读语义） |
| 模块 | frontend / table |
| 现象 | `view` 权限用户手动访问 `/table/7/design` 可正常加载字段列表与“添加字段/保存/删除字段”，直到点击保存才收到 403；`none` 与 `hidden` 角色也能进入该页面骨架。 |
| 复现步骤 | 1. 以 `view` 用户登录；2. 地址栏直接打开 `/table/7/design`；3. 观察页面可编辑控件。 |
| 期望 | 非 `manage` 用户应被重定向回表页或显示无权限，不渲染设计器。 |
| 实际 | 设计器完整渲染，可修改字段显示名、类型、必填并点击保存；保存时 403。 |
| 根因 | `frontend/src/router/index.js` 的 `tableDesigner` 路由没有 `beforeEnter` 权限守卫；`frontend/src/views/TableDesigner.vue` 只调用 `store.loadMeta`，未检查 `store.meta.permission`。 |
| 影响面 | 所有 `view/edit` 用户；与 R1 计划中“直接访问设计页是否有前端门控”的怀疑一致。 |
| 建议修复 | 设计页加载元数据后校验 `permission === 'manage'`，否则 toast + 重定向到 `/table/:id`；路由层也可加 `meta.requiresManage` 守卫。 |
| 需补测试 | `TableDesigner redirects non-manage user`、`router guard blocks design route for view user` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-031 |

### P10-022 只读文档页仍显示“新版本”按钮

| 字段 | 内容 |
| --- | --- |
| 级别 | P2（静默失败，交互无反馈） |
| 模块 | doc / frontend |
| 现象 | `view` 权限用户打开文档详情，顶部仍显示“新版本”按钮；点击后没有任何 toast、弹窗或文件选择器，用户不知道发生了什么。 |
| 复现步骤 | 1. 以 `view` 用户打开 `/document/8`；2. 点击“新版本”。 |
| 期望 | 只读用户不显示“新版本”，或显示禁用态并说明需要编辑权限。 |
| 实际 | 按钮可见；点击后 `uploadVersion()` 内 `if (!canEdit.value) return` 直接返回，无任何反馈。 |
| 根因 | `frontend/src/views/DocumentView.vue` 模板中“新版本”按钮没有 `v-if="canEdit"`，函数内用静默 `return` 兜底。 |
| 影响面 | 所有只读用户；与 R1 计划点名的“静默失败”完全一致。 |
| 建议修复 | 按钮加 `v-if="canEdit"`；若保留按钮则改为 `disabled` 并加 `title="需要编辑权限"`，禁止静默 return。 |
| 需补测试 | `DocumentView readonly hides upload version button` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-032 |

### P10-023 字段设计页类型下拉与后端能力不一致

| 字段 | 内容 |
| --- | --- |
| 级别 | P2（规格 5.4“仅允许无损转换”无法通过界面完成） |
| 模块 | table / frontend |
| 现象 | 编辑已有字段时“类型”下拉被 `:disabled="Boolean(activeField.id)"` 锁死，并提示“已有字段的类型不可修改”；但后端 `update_table_structure` 支持 `change_fields[].field_type` 且实现了无损转换白名单。 |
| 复现步骤 | 1. 管理员进入 `/table/7/design`；2. 选中一个已有 `int` 字段；3. 尝试把类型改为 `decimal`。 |
| 期望 | 允许选择无损目标类型（int→decimal），有损转换在选择时提示并拒绝。 |
| 实际 | 下拉禁用，无法发起任何类型变更；界面文案与后端能力相反。 |
| 根因 | `frontend/src/views/TableDesigner.vue` 的类型 `<select>` 固定禁用已有字段，`save()` 的 `change_fields` 也未提交 `field_type`。 |
| 影响面 | 所有需要按规格 5.4 做无损类型演进的管理员；只能新建字段后迁移数据。 |
| 建议修复 | 已有字段允许选择“无损目标类型”，前端维护与后端 `SAFE_TRANSITIONS` 一致的可选项；有损目标置灰并提示“请新建字段后迁移”。 |
| 需补测试 | `TableDesigner allows lossless type change`、`TableDesigner blocks lossy type change` |
| 证据 | `docs/superpowers/reviews/2026-12-04-phase10-evidence.md` E-033 |

