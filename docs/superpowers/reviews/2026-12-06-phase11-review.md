# 阶段十一独立复核（Review）

- 复核日期：2026-12-06
- 复核范围：阶段十一 8 个 Task 的交付，以及阶段十 23 条缺陷的修复真实性
- 复核角色：独立审查员（只读）
- 硬约束：本轮**未修改** `backend/`、`frontend/`、`tests/` 任何文件；未调整断言、未跳过用例、未放宽权限
- 实测环境：Windows + PowerShell 7.6.10，`.venv\Scripts\python.exe`，pytest 串行，MySQL 8.0.45
- 证据文件：`docs/superpowers/reviews/2026-12-06-phase11-review-evidence.md`（EV-1 至 EV-18）
- 一次性探针库：`ds_system_p11rev` / `ds_data_p11rev`、`ds_system_p11probe` / `ds_data_p11probe`，**已全部 DROP**

---

## 一、基线核验（实测，不引用旧数字）

| 项目 | 命令 | 实测结果 | 文档声称 | 一致 |
| --- | --- | --- | --- | --- |
| 工作区 | `git status --porcelain=v1` | 空（干净），HEAD = `bdd27da` | 干净 | ✅ |
| 后端 | `.\.venv\Scripts\python.exe -m pytest -q` | **314 passed**，269.95s，0 failed / 0 skipped | 314 passed | ✅ |
| 前端单测 | `npx vitest run`（frontend） | **13 files / 37 passed**，2.27s | 37 passed（13 文件） | ✅ |
| E2E（第 1 轮） | `npx playwright test` | **16 passed，0 skipped**，27.0s | 16 passed / 0 skipped | ✅ |
| E2E（第 2 轮） | 同上 | **16 passed，0 skipped**，27.5s | 连续两轮 | ✅ |
| 前端构建 | `npm run build` | 成功，1.30s | 通过 | ✅ |
| 业务库残留 | 只读 SELECT | 用户 `e2e%`=0、组 `E2E%`=0、节点 `E2E%`=0（两轮前/后一致：users=5、nodes=10、table_meta=3） | 0 残留 | ✅ |
| 里程碑 tag | `git log -1 v0.9-phase11` | `bdd27da`（annotated tag `1c28960`），即 HEAD，含探针/矩阵/验收 | — | ✅ |

结论：**基线全部成立**，不存在“文档数字好看、实测不成立”的情况。表格中唯一偏差是 `vitest` 文件数与「37 passed（13 文件）」完全一致，`README.md` 写的「后端 310+ passed」是保守表述。

---

## 二、阶段十 23 条缺陷逐条复核

### 汇总表

| ID | 级别 | 模块 | 复核结论 | 复核证据 |
| --- | --- | --- | --- | --- |
| P10-001 | P0 | acl | **已修复**（越权路径全部 404）；但**修复引入新问题 P11-001** | EV-2 / EV-3 |
| P10-002 | P2 | frontend | 已修复（代码），侧栏分支无测试 | EV-17 |
| P10-003 | P1 | table | 已修复（列表 / xlsx / 导入去重三处一致） | EV-8 |
| P10-004 | P1 | doc | 已修复（文档域内按 edit 校验，审计 `old_title` 正确） | EV-9 |
| P10-005 | P2 | table | 已修复（4 个入口统一 400 中文） | EV-6 |
| P10-006 | P2 | frontend | 已修复（代码），**声称的 ESC 用例不存在** | EV-17 |
| P10-007 | P1 | frontend | 已修复（组件级用例正反各一） | EV-17 |
| P10-008 | P1 | acl | 已修复（`principals` 接口），但暴露全量用户清单（P11-012） | EV-10 |
| P10-009 | P1 | table | 已修复（缺列排除 attachment） | EV-8 |
| P10-010 | P2 | doc/table | 已修复（ASCII 回退名非空，4 类文件名实测） | EV-7 |
| P10-011 | P3 | table/doc | 已修复（单 charset） | EV-7 |
| P10-012 | P2 | table | 已修复（文件 + 记录同删） | EV-4 |
| P10-013 | P2 | ops | 已修复（`node.acl.grant` + `source=access_request`） | EV-11 |
| P10-014 | P2 | ops | 已修复（500 带 request_id、无堆栈） | EV-5 |
| P10-015 | P3 | ops | 已修复（405 中文；非 API 路径仍为英文 HTML，可接受） | EV-5 |
| P10-016 | P2 | frontend | **部分修复**：重叠消除，但窄屏把“角色”整列隐藏，与验收口径「角色可读」不符 | EV-17 |
| P10-017 | P3 | frontend | 已修复（CSS），但对应用例是空断言 | EV-17 |
| P10-018 | P2 | ops | 已修复（审批用例真实断言 201→批准→permission=view） | EV-12 |
| P10-019 | P2 | ops | 已修复（业务库零残留）；E2E 库仍有 1 个 `e2edisabled*` 残留（P11-008） | EV-12 |
| P10-020 | P3 | ops | **部分修复**：无断言用例=0，但仍有 2 处区间断言掩盖缺陷（P11-010） | EV-14 |
| P10-021 | P1 | frontend | 已修复（设计页非 manage 重定向） | EV-17 |
| P10-022 | P2 | frontend | 已修复（`v-if="canEdit"`） | EV-17 |
| P10-023 | P2 | frontend | 已修复（无损白名单与后端一致；有损置灰）；**“有损被拒”用例缺失** | EV-17 |

统计：已修复 20 / 部分修复 2（P10-016、P10-020）/ 已修复但引入新问题 1（P10-001）。

### 逐条四段

#### P10-001 祖先保密 + 子节点单独授权越权
- **结论**：已修复（四个 200 → 404），但修复引入 P11-001（继承 view 被误伤）。
- **代码证据**：`backend/services/acl.py:225 assert_node_visible`（先判 deleted、再 `confidential_visible_ancestors`、再 `effective_permission`）；`backend/services/tables.py:get_table_meta`、`backend/services/documents.py:_require`、`backend/services/attachments.py:_require_edit/_require_view`、`backend/services/acl_view.py:acl_panel/grant_principals`、`backend/services/recycle_bin.py`、`backend/utils/permissions.py:require_node_permission` 全部改走统一门控。
- **测试证据**：`tests/test_confidential_visibility.py` 5 例，断言到 `error` 文案（`资料表不存在` / `文档不存在` / `节点不存在`）而非仅 200/404，能发现回归。**缺口**：`test_confidential_ancestor_with_view_still_allows_subtree` 只测“直接授予保密祖先 view”，未测“从外层非保密祖先继承 view”，正是 P11-001 漏网处。
- **证据编号**：E-001（原缺陷）+ EV-2（复核）。

#### P10-002 根分类页硬编码 manage
- **结论**：已修复。
- **代码证据**：`frontend/src/views/CategoryView.vue:12` `v-if="isRoot && isAdmin"`、`:130 isAdmin = auth.user?.role === 'admin'`；`frontend/src/components/SideTree.vue:28` `v-if="!collapsed && isAdmin"`。
- **测试证据**：`tests/phase11.spec.js` 「root category hides create button for non-admin」断言 `.category__actions` 不含“新建分类”，可发现回退；但**只有非管理员一侧，无管理员正例**；侧栏 `SideTree` 管理员的“+ 新建”无任何用例（`tests/sidebar.spec.js` 不含 `新建` 关键字）。
- **证据编号**：E-002 + EV-17。

#### P10-003 整数 0/1 变布尔
- **结论**：已修复。
- **代码证据**：`backend/services/field_types.py:serialize_value`（已删除 `int in (0,1) → bool`）；`backend/services/table_rows.py:127 serialize_field_value`（仅 `field_type == 'bool'` 时转 bool）。
- **测试证据**：`test_int_zero_and_one_stay_integer_in_rows`（断言 `values == [0,1,2]` 且 `type is int`）、`test_int_zero_and_one_export_as_numeric_cells`（断言 openpyxl `data_type == 'n'`）、`test_bool_field_still_serializes_boolean`——三条都能发现原缺陷。实测补充：列表 `[(0,int),(1,int),(2,int)]`、xlsx `[[0,'n'],[1,'n'],[2,'n']]`、导入去重按 0/1 命中 1 行重复、导入后 0/1 仍为 int。
- **证据编号**：E-003 + EV-8。

#### P10-004 edit 用户无法重命名文档
- **结论**：已修复。
- **代码证据**：`backend/services/documents.py:rename_document` 改为 `_require(document, user, 'edit')` + `nodes.apply_node_name`（纯改名，不做 manage 校验）；`backend/routes/documents.py:update_document` 记录 `detail={'old_title': old_title}`。
- **测试证据**：`test_edit_user_can_rename_document` 断言 200 且 `document.title` 变更；`test_edit_user_cannot_rename_category_or_table` 断言 403 + `'权限' in error`。实测另外确认审计 `detail.old_title="说明"`、空标题返回 400「名称不能为空」。
- **补充**：`apply_node_name → _check_name_conflict` 只对 **category / table** 做同级重名检查，文档改名因此**不受同级重名限制**（实测可产生两个同名文档）。计划里“仍走同级重名规则”对文档并不成立，属口径差异，不构成越权。
- **证据编号**：E-004 + EV-9。

#### P10-005 非法分页参数 500
- **结论**：已修复。
- **代码证据**：`backend/utils/params.py:parse_positive_int`；调用点 `routes/tables.py:190`、`routes/audit.py:21`、`services/notifications.py:72`、`services/recycle_bin.py:138`、`services/access_requests.py:87`。
- **测试证据**：`test_rows_invalid_page_returns_400`（断言 400 且 `'page' in error`）；同类断言分散在 notifications/recycle/audit 用例。实测 `page=0 / -1 / abc / 1.5`、`page_size=abc / 0` 全部 400 中文；空白值回落默认值。
- **证据编号**：E-005 + EV-6。

#### P10-006 分类页“更多”菜单 ESC 不关闭
- **结论**：已修复（代码），**验证缺失**。
- **代码证据**：`frontend/src/views/CategoryView.vue:37` `@keydown.esc="closeMore"`；`:405 toggleMore` 打开后聚焦首项；`:414 closeMore` 关闭后归还焦点（用 `document.querySelector('.category__actions .button--ghost')` 全局查找）。
- **测试证据**：计划与验收表声称 `frontend/tests/phase11.spec.js` 覆盖「ESC 关闭并归还焦点」，**该用例不存在**（全仓 `grep -rn "Escape" frontend/tests` 无 CategoryView 相关用例，仅 `a11y.spec.js`/`dialogs.spec.js` 测 TopBar 与对话框）。→ P11-007。
- **证据编号**：E-006 + EV-17。

#### P10-007 只读用户附件面板可上传/删除
- **结论**：已修复。
- **代码证据**：`frontend/src/components/AttachmentPanel.vue` 上传/删除均由 `canEdit` 控制；`frontend/src/views/TableView.vue` 传入 `canEdit`。
- **测试证据**：`tests/attachment-panel.spec.js` 两例（`canEdit:false` 无 upload/remove 且仍可下载、`canEdit:true` 有两者），断言 DOM 存在性，可发现回退。计划要求的 `TableView readonly attachment panel hides upload and delete` 实际落在组件级，不是 TableView 级；TableView 本身无任何单测。
- **证据编号**：E-007 + EV-17。

#### P10-008 普通 manage 用户授权面板主体为空
- **结论**：已修复。
- **代码证据**：新增 `backend/services/acl_view.py:grant_principals`（内部 `assert_node_visible(user, node, 'manage')`），路由 `backend/routes/nodes.py:acl_principals_endpoint` `GET /api/nodes/{id}/acl/principals`；前端 `AclPanel` 改调用。
- **测试证据**：`tests/test_nodes_api.py` 的 `test_manage_user_can_list_grant_principals`、`test_acl_panel_principals_requires_manage`。实测：mgr 200 / ro 403 / nobody 403 / 保密节点 404，稳定。
- **风险**：接口返回**全部**用户（含 admin / pending / disabled、含自己），无分页 → P11-012。
- **证据编号**：E-008 + EV-10。

#### P10-009 含附件字段的表导入必失败
- **结论**：已修复。
- **代码证据**：`backend/services/table_import.py:221-225` 缺列计算 `if field['field_type'] != 'attachment'`；`:236` 行循环跳过附件列。
- **测试证据**：`test_import_table_with_attachment_field_ignores_attachment_column` 与 `test_import_table_missing_text_column_still_fails`（后者保证“跳过”没变成“放过一切”）。
- **证据编号**：E-011 + EV-8。

#### P10-010 中文文件名 ASCII 回退名为空
- **结论**：已修复。
- **代码证据**：`backend/routes/documents.py:download_version` 与 `routes/tables.py:download_attachment_endpoint` 在 `send_file` 之后显式覆盖 `Content-Disposition` 为 `content_disposition(...)`；`backend/utils/http.py:_ascii_fallback` 在去扩展名后为空时回退 `download` / `download.ext`。
- **测试证据**：`test_chinese_document_download_ascii_fallback_not_empty`、`test_chinese_attachment_download_ascii_fallback_not_empty` 均断言 fallback 非空、不等于 `.txt`、带原扩展名。实测四种文件名：`中文说明.txt`→`____.txt`；`中文报告`（无扩展名）→`download`；`a"b.txt`→`ab.txt` + `%22`；`x\y.txt`→`xy.txt` + `%5C`。
- **证据编号**：E-012 + EV-7。

#### P10-011 响应头重复 charset
- **结论**：已修复。
- **代码证据**：`backend/services/table_export.py:205` `mime = 'text/csv'`（不再自带 charset）；`backend/routes/documents.py:207` `mimetype='text/plain'`。
- **测试证据**：`test_csv_export_content_type_single_charset`、`test_text_preview_content_type_single_charset` 断言 `Content-Type.count('charset=') == 1`。实测 `text/csv; charset=utf-8`、`text/plain; charset=utf-8`。
- **证据编号**：E-013 + EV-7。

#### P10-012 彻底删除表后附件文件残留
- **结论**：已修复。
- **代码证据**：`backend/services/recycle_bin.py:purge_table_nodes` 先 `purge_attachments_for_table(meta)` 再 `drop_physical_table`；`backend/services/attachments.py:purge_attachments_for_table` 删文件 + 删记录。
- **测试证据**：`tests/test_tables_api.py:test_purge_table_removes_attachment_files` 断言记录 0 且 `os.path.exists(path) is False`，能发现回归。
- **残余风险**：文件先删、物理表后 drop；若 drop 失败，事务回滚只会恢复记录、文件已不可恢复（见回归风险 R-4）。
- **证据编号**：E-015 + EV-4。

#### P10-013 审批批准未记录 ACL 授权审计
- **结论**：已修复。
- **代码证据**：`backend/services/access_requests.py:repo 171-186`：`record_audit('node.acl.grant', detail={'source': 'access_request', 'request_id': ...})`；路由层 `access_request.review` 审计保留。
- **测试证据**：`test_approve_access_request_records_acl_grant_audit`。实测审计行 `{"action":"node.acl.grant","detail":{"permission":"view","source":"access_request","request_id":1,...}}`。
- **噪声**：即使节点上已存在 ≥view 的授权（实际未变更），仍会写一条 grant 审计。
- **证据编号**：E-016 + EV-11。

#### P10-014 未捕获异常缺上下文字段
- **结论**：已修复。
- **代码证据**：`backend/errors.py:62 handle_unhandled_error`（request_id / user_id / method / path / status / duration_ms，响应无堆栈）；`backend/app.py:_register_request_context` 生成 `g.request_id`。
- **测试证据**：`test_unhandled_exception_returns_request_id`（500 + 中文 + `X-Request-Id` + body.request_id 一致）、`test_error_log_contains_user_and_path`（日志含 6 个维度）。两例依赖 `ENABLE_TEST_ERROR_ROUTE` 的专用路由（`/api/_test_boom`、`/api/_test_log_boom`），仅测试态注册。实测：无 `Traceback`/`RuntimeError` 泄漏。
- **证据编号**：E-018 + EV-5。

#### P10-015 405 暴露英文描述
- **结论**：已修复。
- **代码证据**：`backend/errors.py:HTTP_MESSAGES`（400/401/403/404/405/413/415/429）+ `handle_http_error`。
- **测试证据**：`test_method_not_allowed_returns_chinese_message` 断言 `error == '请求方法不被允许'`。实测同样成立；非 `/api/` 路径仍是 Werkzeug 英文 HTML 405（对 SPA 静态资源可接受，但意味着错误文案策略是“双轨”）。
- **证据编号**：E-019 + EV-5。

#### P10-016 390px 用户管理行重叠
- **结论**：**部分修复**。
- **代码证据**：`frontend/src/views/AdminUsersView.vue:283` `@media (max-width: 767px)` 改为 grid 两行（`avatar/name/status` + `avatar/email/actions`）、`:300 .user-row__main{display:contents}`、`:317 .user-row__role{display:none}`、操作区 `opacity:1`。重叠确实消除。
- **测试证据**：`tests/phase11.spec.js` 「admin user row exposes status and role」只断言 `row.text()` 含 `admin`/`管理员` 且 actions `isVisible()`；jsdom 不计算布局，**断言与 390px 无关**，无法发现本次或下次的布局回归。同时该断言与实现矛盾：窄屏下 `.user-row__role` 是 `display:none`，“角色可读”并不成立。→ P11-007。
- **证据编号**：E-022 + EV-17。

#### P10-017 390px 回收站按钮换行
- **结论**：已修复（CSS），验证无效。
- **代码证据**：`frontend/src/views/RecycleBinView.vue:148-166` `.batch-card__restore/.batch-card__purge` 加 `white-space: nowrap`；`:172` `@media (max-width:767px)` 批次卡纵向、操作右对齐。
- **测试证据**：`tests/phase11.spec.js` 「recycle bin keeps action buttons on one line class」唯一断言是 `wrapper.find('.recycle__list').exists()).toBe(false)`——该选择器在组件里根本不存在，断言恒真，与按钮换行毫无关系。→ P11-007。
- **证据编号**：E-023 + EV-17。

#### P10-018 E2E 审批用例恒被静默跳过
- **结论**：已修复。
- **代码证据**：`frontend/e2e/smoke.spec.js:83-103` 单独建 `E2E申请根-*` 根分类与子节点，与已授权的 `rootId` 无继承关系；`:351` 审批用例断言 `created.status()===201` → 批准 → `GET /api/nodes/{nodeId}` 为 200 且 `node.permission==='view'`；无 `test.skip` 兜底（仅保留 `test.skip(!ADMIN_PASSWORD)` 的环境守卫）。
- **测试证据**：两轮实测均 16 passed / 0 skipped，审批用例两轮均通过。
- **证据编号**：E-025 + EV-12。

#### P10-019 E2E 在业务库永久残留测试数据
- **结论**：已修复（业务库）；E2E 库仍有单轮残留（P11-008）。
- **代码证据**：`frontend/playwright.config.js` 双 webServer（后端 `run_e2e_server` 固定 5002 + 前端 5174）；`backend/scripts/run_e2e_server.py:41 reset_databases()` 用 `ds_system_e2e` / `ds_data_e2e`；`smoke.spec.js:161 afterAll` 调 `backend.scripts.e2e_cleanup`。
- **测试证据**：两轮 E2E 前后业务库 `users=business 5 / nodes=10 / e2e 残留 0` 完全不变（只读 SELECT 实测）。缺陷已消除。
- **残余**：`e2e_cleanup` 前缀是 `e2euser`，覆盖不到 smoke 里创建的 `e2edisabled*` 用户，本轮结束后 E2E 库留存 1 个用户；因 `run_e2e_server` 每轮重建库，不会跨轮累积。
- **证据编号**：E-026 + EV-12。

#### P10-020 后端断言强度不足
- **结论**：**部分修复**。
- **代码证据**：`tests/` 全量 AST 扫描（EV-14）：`no_assert` 用例 = 0（原 7 个已补）。
- **测试证据**：仍存在 2 处“区间断言”，且都恰好掩盖了真实问题：`tests/test_tables_api.py:301 assert response.status_code in (403, 400)`（实际 400 来自 `parent_id is None` 的入参校验，鉴权根本没走到）；`tests/test_confidential_visibility.py:215 assert restore.status_code in (403, 404)`（实际 403，规格要求 404，见 P11-005）。→ P11-010。
- **证据编号**：E-027 + EV-14。

#### P10-021 只读用户可进入字段设计页
- **结论**：已修复。
- **代码证据**：`frontend/src/views/TableDesigner.vue:158-162` `load()` 中 `if (store.meta.permission !== 'manage') → toast + router.replace({name:'table'})`。
- **测试证据**：`tests/designer.spec.js` 断言 `toast('只有可管理用户才能修改字段设计','error')` 与 `replace({name:'table',params:{tableId:'7'}})`，能发现回归。
- **证据编号**：E-031 + EV-17。

#### P10-022 只读文档仍显示“新版本”
- **结论**：已修复。
- **代码证据**：`frontend/src/views/DocumentView.vue:11` `v-if="canEdit && !store.document?.is_pdf"`，`:100 canEdit` 由 `permission in ['edit','manage']` 推导。
- **测试证据**：`tests/phase11.spec.js` 「readonly document hides upload version button」断言整页文本不含“新版本”（mock 的 document permission=view）。断言有效。
- **证据编号**：E-032 + EV-17。

#### P10-023 类型下拉与后端能力不一致
- **结论**：已修复（功能），缺“有损被拒”用例。
- **代码证据**：`frontend/src/views/TableDesigner.vue:127 SAFE_TRANSITIONS`（text→textarea、int→decimal/text、decimal→text、bool→text、date→datetime）与后端 `backend/services/tables.py:SAFE_TRANSITIONS` **逐项一致**；`typeOptions` 对非自身且非无损项置 `disabled`；`save()` 提交 `change_fields[].field_type`。
- **测试证据**：`tests/phase11.spec.js` 「designer submits lossless type change」断言 payload `change_fields[0].field_type === 'decimal'`；计划里要求的 `TableDesigner blocks lossy type change` **不存在**。后端 `_apply_type_change` 对 `LOSSY_TRANSITIONS` 返回 400 的路径由 `tests/test_table_schema.py`/`test_tables.py` 间接覆盖（无前端断言）。
- **证据编号**：E-033 + EV-17。

---

## 三、新发现问题

> 编号 P11-001 起。分级沿用阶段十口径：P0 数据/越权、P1 主流程或安全、P2 契约/一致性/可观测、P3 规范与文案。
> 无法稳定复现的内容放“观察项”，不占编号（见文末）。

### 处置状态总表（阶段十二 Task8 回写，2026-12-06）

| 编号 | 级别 | 处置 | 修复提交 / 说明 |
| --- | --- | --- | --- |
| P11-001 | P1 | ✅ 已修复 | `592b513` Task1 主体 + `0c8f2a1` 补齐遗漏点（`/children`、搜索仍用旧口径） |
| P11-002 | P1 | ✅ 已修复 | `c903a88` Task2 库名守卫 + dry-run + `--apply`（并附事故复盘 `725cd9c`） |
| P11-003 | P2 | ✅ 已修复 | `5484736` Task3 运行时目录 + 测试隔离 |
| P11-004 | P2 | ✅ 已修复 | `5484736` Task3 探针一次性工作目录 + manifest |
| P11-005 | P2 | ✅ 已修复 | `ed57052` Task4 回收站 403/404 分流 |
| P11-006 | P2 | ✅ 已修复 | `5484736` Task3 探针目录隔离后重跑无副作用 |
| P11-007 | P2 | ✅ 已修复 | `33cc205` Task5 5 条真实浏览器断言 + 5/5 反向验证 |
| P11-008 | P2 | ✅ 已修复 | `c903a88` Task2 dry-run 默认 + `--apply` 显式化 |
| P11-009 | P3 | ✅ 已修复 | `0408013` Task6 5 路由 10 例 + 路由覆盖扫描 |
| P11-010 | P3 | ✅ 已修复 | `0408013` Task6 2 处区间断言改精确断言 |
| P11-011 | P3 | ✅ 已修复 | `ed57052` Task4 非管理员先判权限再判存在性 |
| P11-012 | P3 | ✅ 已修复 | `0c7f3d5` Task7 principals 只返回 active、排除自己、可搜索分页 |
| P11-013 | P3 | ✅ 已修复 | `ed57052` Task4 同 P11-011 一并消除存在性 oracle |
| P11-014 | P3 | ✅ 已修复 | `0408013` Task6 500 守卫 + Task8 请求 ID 全链路 |
| P11-015 | P3 | ✅ 已修复 | Task8 文档校正（矩阵 64 路由 / 67 探测行） |
| P11-016 | P3 | ✅ 已修复 | Task8 `after_request` 回写 `X-Request-Id` + CORS 暴露 |
| P11-017 | P3 | ✅ 已修复 | `ed57052` Task4 附件下载校验 `row_id` |

> 结论：17 条全部处置完毕，无遗留延后项。回归风险 R-2 由 Task6 的 500 守卫闭环；
> R-8 由 Task3 闭环。其余 R-x 为设计取舍，仍在观察。

### P11-001（P1）保密子树“仅继承 view”的用户被误伤：树里可见、点开 404

- **模块**：acl / node / tree
- **现象**：用户对**外层非保密**分类有 `view`（按规格 4.2「只增不减继承」其对该保密子分类的有效权限就是 `view`），`GET /api/nodes/tree` 正常返回该保密子树（`permission=view`），但 `GET /api/nodes/{id}`、`/children`、`/api/tables/{id}`、`/api/documents/{id}` 全部 404。
- **根因**：`backend/services/acl.py:218-223` 中 `confidential_visible_ancestors` 用 **`direct_permission_map`（直接授权）** 判定保密祖先是否可见，而 `assert_node_visible` 随后用 `effective_permission`（继承后）判权限；`backend/services/nodes.py:382` 的树裁剪用的又是有效权限。三处口径不一致，只有“直接授予保密祖先”这一条路能通过。
- **最小复现步骤**：
  1. 管理员建根分类 A（非保密），在 A 下建子分类 B（`is_confidential=true`），B 下建资料表 T；
  2. 只给普通用户 U 授予 **A** 的 `view`（**不**给 B 任何授权）；
  3. 用 U 调用 `GET /api/nodes/tree` → B、T 均出现且 `permission=view`；
  4. 用 U 调用 `GET /api/nodes/{B}` → `404 {"error":"节点不存在"}`；`GET /api/tables/{T}` → `404 {"error":"资料表不存在"}`。
- **期望**：与树、与规格 4.2 规则 1 一致——有效权限为 `view` 即可见；或明确改为“保密节点必须直接授权”，并同步修正树裁剪与规格文档。
- **影响面**：任何“分类树交付给组/用户、子树内个别节点标注保密”的用法都会踩到；表现为“左侧看得见、点进去说没有”，是阶段十一门控过严的回归。
- **现有测试为何漏掉**：`tests/test_confidential_visibility.py:test_confidential_ancestor_with_view_still_allows_subtree` 只在**保密节点自身** `grant(...)`，没有覆盖“从外层继承”。
- **证据**：EV-3。

### P11-002（P1）E2E 工具无“拒绝对业务库运行”保护，误配置即 `DROP DATABASE`

- **模块**：ops / scripts
- **现象**：`backend/scripts/run_e2e_server.py:20-21` 直接 `os.getenv('E2E_SYSTEM_DB', 'ds_system_e2e')`，`:41-44 reset_databases()` → `init_db.ensure_database(reset=True)` → **`DROP DATABASE IF EXISTS`**；`backend/scripts/e2e_cleanup.py:27-28` 同款环境变量，`:116` 按 `Node.name.like('E2E%')` 物理删除节点（含 `drop_physical_table`、版本文件、附件），`:85 cleanup()` 按用户名/组名前缀物理删除。**两处都没有“若库名属于 ds_system / ds_data 就拒绝执行”的保护。**
- **最小复现步骤**：
  1. `$env:E2E_SYSTEM_DB='ds_system'`；
  2. 运行 `python -m backend.scripts.run_e2e_server`（或 `npx playwright test` 触发 webServer）；
  3. 观察日志/`SHOW DATABASES`：业务库被 DROP 并重建为空库 —— 不可回滚（只能靠 `backups/` 恢复）。
  更隐蔽的第二种：`python -m backend.scripts.e2e_cleanup` 指向业务库时，任何名字以 `E2E` 开头的业务节点会被物理删除、其物理表被 drop。
- **期望**：脚本启动前硬校验库名（`ds_system`/`ds_data` 直接 `sys.exit(1)`，且要求库名以 `_e2e` 结尾），并在不在 E2E 库时拒跑 `cleanup()`；节点清理加 `created_by ∈ e2e 用户` 或批次白名单，禁止按名字通配删。
- **影响面**：环境变量被 shell 会话/CI 残留、复制粘贴文档示例时即可触发；属不可逆操作。
- **证据**：EV-15。

### P11-003（P2）`UPLOAD_FOLDER` 配置覆盖不生效，探针/测试文件写进业务上传目录

- **模块**：ops / attachments / documents
- **现象**：`backend/services/attachments.py:8`、`backend/services/document_files.py:7`、`backend/services/backup.py:9` 均在 **import 时** `from ..config import UPLOAD_FOLDER`，不读 `app.config['UPLOAD_FOLDER']`。因此 `permission_matrix_probe.py:216` 里那句 `'UPLOAD_FOLDER': os.path.join(UPLOAD_FOLDER, 'p11probe')` 完全无效，探针附件/文档版本仍落进真实 `backend/uploads/{attachments,documents}/<业务同号 ID>/`。
- **最小复现步骤**：
  1. 运行 `python -m backend.scripts.permission_matrix_probe --output <临时路径>`；
  2. `find backend/uploads -newermt '<运行时刻>'` → 出现 `probe-*.txt`；
  3. 这些文件与业务表（`table_meta.id` 相同号段）共用目录树。
- **影响面**：`docs` 里“探针库一次性、不动业务”只对 DB 成立；文件侧未隔离，长期会累积孤儿文件（与 P10-012 同类存储泄漏），且 E2E 同理（`run_e2e_server` 根本未覆盖 `UPLOAD_FOLDER`）。
- **建议**：把 UPLOAD_FOLDER 收进 `current_app.config` 读取（或提供 `get_upload_folder()`），并让探针/E2E 使用独立子目录 + 运行期断言路径不含业务库名。
- **证据**：EV-16。

### P11-004（P2）权限矩阵探针会触发业务库全量备份并写入 `backups/`

- **模块**：ops
- **现象**：`permission_matrix_probe.py:71` 有 `('admin.backup.post', 'POST', '/api/admin/backup')`，路由 `backend/routes/admin_backup.py:38` 调 `services/backup.create_backup()`，而 `backend/services/backup.py` 的 `DB_CONFIG / DATASHARE_DB_CONFIG` 同样是 import 时的**业务库**配置。本轮复跑实测生成 `backups/ds_backup_20261204_155340.zip`，其内含 `ds_system.sql`、`ds_data.sql` 与业务 uploads 全量。
- **最小复现步骤**：跑一次探针 → `ls backups/` 多一个 zip → `unzip -l` 可见 `ds_system.sql`。
- **影响面**：探针在文档里被描述为“不写业务库”的安全操作，实际每跑一次就把业务数据落盘一份（含真实业务数据 + 探针垃圾文件），既污染备份目录，也扩大了敏感数据的落盘点。
- **建议**：探针里把 `admin.backup.post` 换成 dry-run 或跳过；backup 服务改为读 `current_app.config`，探针注入临时备份目录。
- **证据**：EV-16。

### P11-005（P2）回收站对“保密批次”返回 403 而非 404，且 403/404 可区分批次存在性

- **模块**：acl / recycle
- **现象**：`backend/services/recycle_bin.py:109-123 _require_batch_manage` 用 `try: assert_node_visible(...) except ApiError: continue`，把门控抛出的 **404（保密隐藏）** 和 **403（无权限）** 一起吞掉，最终统一 `raise ApiError('没有权限操作该回收站条目', 403)`。实测：保密批次 `POST /api/recycle-bin/<batch>/restore` → 403「没有权限操作该回收站条目」；不存在的批次 → 404「回收站条目不存在」。
- **违反**：规格 15「保密节点按不存在处理（404）」；并且形成“存在=403 / 不存在=404”的存在性 oracle，可枚举他人批次 ID。
- **最小复现步骤**：
  1. 管理员在保密分类下建表并删除（产生批次 B1）；
  2. 普通用户 U（只有子节点授权，无保密祖先权限）调用 `POST /api/recycle-bin/B1/restore` → 403；
  3. 调用 `POST /api/recycle-bin/notexist/restore` → 404。两者可区分。
- **现有测试为何漏掉**：`tests/test_confidential_visibility.py:215` 断言 `restore.status_code in (403, 404)`，正好把该偏离判为通过。
- **建议**：`_require_batch_manage` 区分异常类型：保密命中 → 404；纯权限不足 → 403；未知批次 → 404。
- **证据**：EV-4 / EV-14。

### P11-006（P2）权限矩阵有多个格子是探针串行副作用/占位符造成的假象

- **模块**：ops / 测试基座
- **现象**（均可从代码确定，非主观推断）：
  | 矩阵行 | 现象 | 原因 |
  | --- | --- | --- |
  | `admin.users.put` | admin 显示 404 | `permission_matrix_probe.py:441` `self_id=context['user_ids'].get(role, 0)`，而 `user_ids` 只有 mgr/ed/ro/none/hidden/pending/disabled，**没有 admin** → 请求打到 `/api/admin/users/0` |
  | `admin.access.review` | mgr/ed/ro/none/hidden 全为 409 | `:466` 按 `ROLES` 顺序执行，admin 先批准，后续角色拿到「已处理」409，鉴权未生效 |
  | `recycle.restore` / `recycle.purge` | 非 admin 全为 404 | 同上：admin 先恢复/彻底删除，批次已不存在 |
  | `tables.import` | 全员 400 | 上传的是 `b'not-a-real-xlsx'`，解析先于鉴权失败 |
  | `rows.import` | ed/mgr 400、ro 403 | 400 才是“通过鉴权后的解析失败”，矩阵未标注这一含义差异 |
- **影响面**：`docs/superpowers/reviews/2026-12-05-phase11-permission-matrix.md` 被当作“67 接口 × 8 角色 无未确认格”的结论依据，但上述格子的数值**不能**证明权限边界。
- **建议**：每个写/状态型接口为各角色准备独立资源（探针已对部分写接口这么做，状态型没做），或用独立 DB 快照逐角色重置；矩阵表加“该格验证的是什么”列。
- **可复现性**：矩阵本体可复现（EV-13 diff 完全一致），所以这是“结论强度”问题，不是可复现性问题。
- **证据**：EV-13。

### P11-007（P2）阶段十一验收表声称的前端用例不存在或为空断言

| 验收表声称的用例 | 实际情况 | 结论 |
| --- | --- | --- |
| `CategoryView more menu closes on Escape and restores focus` | 全仓无该用例（`grep -rn "Escape" frontend/tests` 无 CategoryView） | 用例不存在 |
| `AppLayout sidebar create-root hidden for non-admin` | 不存在；`tests/sidebar.spec.js` 不含“新建/新建分类”断言 | 用例不存在 |
| `RecycleBinView 390px action buttons stay single line` | 存在同名用例，但断言 `find('.recycle__list').exists()===false`（该类名在组件中不存在），恒真 | 空断言 |
| `AdminUsersView 390px row keeps username and role readable` | 只断言文本包含 `admin`/`管理员` 与 actions 可见；jsdom 不算布局，且窄屏 CSS 为 `.user-row__role{display:none}` | 断言与验收口径相反 |
| `TableDesigner blocks lossy type change` | 不存在（只有 lossless 一例） | 用例缺失 |

- **影响面**：P10-006 / P10-016 / P10-017 / P10-023 的“已修复”结论缺少可执行的回归防线；后续任何 CSS/交互变更都不会被发现。
- **建议**：CSS 类断言改为视觉回归（Playwright 截图 + 断言 boundingBox 不重叠、按钮单行 `scrollHeight <= offsetHeight*1.2`）或在 E2E 复用真实浏览器 390px 视口；ESC/焦点用真实 `keyboard.press('Escape')` + `document.activeElement` 断言。
- **证据**：EV-17。

### P11-008（P2）E2E 清理前缀与实际创建的用户名不一致，且 afterAll 未校验残留

- **模块**：ops / E2E
- **现象**：`frontend/e2e/smoke.spec.js:312` 创建 `e2edisabled<ts>` 用户；`backend/scripts/e2e_cleanup.py:29 DEFAULT_USER_PREFIX='e2euser'` → 清理不到。实测每轮 E2E 结束后 `ds_system_e2e` 有 1 个 `e2e%` 用户（`users_like_e2e=1`，`users_like_e2euser=0`）。因 `run_e2e_server` 每轮重建库，不跨轮累积。
- **另**：计划 Task1 要求「afterAll 调用清理脚本，并断言业务库无 E2E 残留（通过只读查询脚本）」，`smoke.spec.js:161-170` 只 `execFileSync` 且丢弃输出，**没有任何断言**。
- **影响面**：`test_cleanup_removes_e2e_users_and_groups` 也只用 `e2euser_cleanup` 一个前缀样本，测不出这条缝隙；“E2E 结束后零残留”的结论靠人工查库而非自动化。
- **建议**：统一命名前缀（如全部 `e2e`），清理后在同一用例里调用只读统计脚本并断言 0。
- **证据**：EV-12。

### P11-009（P3）5 个 HTTP 路由没有路由级测试（其中 1 个全仓零测试）

- **现象**（脚本对 64 个 `/api/` 路由 × 方法逐一比对 `tests/` 文本，见 EV-14）：
  | 路由 | 覆盖情况 |
  | --- | --- |
  | `POST /api/auth/logout` | **全仓零测试**（仅出现在探针的 endpoint 映射表里） |
  | `GET /api/access-requests/mine` | 仅 service 层 `list_my_requests` 有测试 |
  | `GET /api/admin/access-requests` | 仅 service 层 `list_pending` 有测试 |
  | `POST /api/admin/access-requests/<id>/review` | 仅 service 层 `review_request` 有测试，路由的 `approve` 缺参 400、审计写入、响应结构未测 |
  | `POST /api/notifications/read-all` | 仅 service 层 `mark_all_read` 有测试 |
- **影响面**：路由层的鉴权装饰、参数校验、响应结构（含前端契约）无回归保护；例如 `logout` 的 token 失效语义完全无测试。
- **建议**：至少补 `logout`（含失效后再用旧 token 401）与 `review` 路由的 400/403/409 三态。
- **证据**：EV-14。

### P11-010（P3）两处区间断言掩盖真实缺陷

- `tests/test_tables_api.py:290-301 test_non_admin_cannot_create_root_table` 断言 `status_code in (403, 400)`；实际返回 400「请选择分类后再建表」（`routes/tables.py` 先判 `parent_id is None`），**鉴权分支从未被执行**，测试名与断言不符。
- `tests/test_confidential_visibility.py:215 assert restore.status_code in (403, 404)` 直接掩盖 P11-005。
- **建议**：把区间断言改为精确期望值，并对权限类用例追加 `error` 文案断言。
- **证据**：EV-14。

### P11-011（P3）分页参数：`page_size` 超上限静默截断、全角数字被接受

- **实测**：`page_size=201/1000` → 200 且响应回显 `page_size=200`（`backend/utils/params.py:31` 静默 clamp）；`page=１`（全角）→ 200 且 `page=1`（Python `int()` 接受全角数字）；`page=1.5` → 400。
- **评估**：与 P10-005 的目标（非法值 400）不冲突，属**契约未定义**：静默截断不可用于发现前端 bug，且全角输入被悄悄接受。建议在接口文档写明上限语义，并对 `page_size` 超限返回 400 或至少在前端提示实际生效值。
- **证据**：EV-6。

### P11-012（P3）`/acl/principals` 暴露全量用户清单，可给 pending/disabled 账号授权

- **实测**：任何 `manage` 用户调用 `GET /api/nodes/{id}/acl/principals` 得到 `user_count=7`，含 `admin`、`pending`、`disabled`、以及**自己**；`has_email=false`（无邮箱泄露）、`has_pagination=false`（无分页）。`POST /acl` 给 `pending` 用户授权返回 201。
- **评估**：这不是越权（`manage` 用户本就要选人授权），但等于把全站用户名清单（含未审批/停用账号）开放给所有 manage 用户，且规模增长后无分页；给自己授权也是无效操作。
- **建议**：默认只返回 `status='active'` 且非自己的用户，或加 `q` 搜索 + 分页；把“是否允许给 pending/disabled 授权”写进规格。
- **证据**：EV-10。

### P11-013（P3）两处“先判存在、再判权限”形成资源存在性 oracle

- `backend/services/recycle_bin.py:_batch_nodes` 先 404「回收站条目不存在」，权限检查在后（P11-005 同源）。
- `backend/services/access_requests.py:review_request` 先 `request.status != 'pending' → 409` / `request is None → 404`，再判 manage。实测 `POST /api/admin/access-requests/999/review`（ed 角色）→ 404「申请不存在」，而存在的申请 → 403。任何登录用户可枚举申请 ID 存在性。
- **建议**：非管理员先做权限判定（统一 403/404），或对无权用户直接返回 404。
- **证据**：EV-13（抽查项）+ 代码行号。

### P11-014（P3）观察项收口不完整：O-001 已随门控修复但未记录，O-005 仍未处理

- **O-001**（`/api/nodes/{id}/acl/explain` 对无权限用户 200 并暴露祖先名）：阶段十一矩阵显示 `none/hidden = 403`，本轮实测 `nodes.acl.explain/none → 403 没有访问该节点的权限`，**实际已修复**，但计划/验收文档未登记（顺带修复），结论链缺一环。
- **O-005**（`console.error` 残留）：`frontend/src/store/auth.js:74`、`views/LoginView.vue:97`、`views/RegisterView.vue:97` 仍在，阶段十一计划未提及。
  - **处置（阶段十二 Task8）**：已新增 `frontend/src/utils/log.js:logError()`，只输出「状态码 + request_id + 文案」，不含响应体；三处调用点已改；`tests/test_request_id.py` 静态断言锁住"不得再出现裸 `console.error`"。
- **O-002/O-003/O-004**：O-002 延后已记录；O-003 的旧表已清（`ds_data` 现 3 张表）、分词/通知已读时间/nssm 明确延后；O-004 已完成（备份 `ds_backup_20261204_122043.zip` 存在）。
- **证据**：EV-18。

### P11-015（P3）文档与事实不一致（验收表 / 接口数 / 提交表）

- `docs/superpowers/reviews/2026-12-05-phase11-acceptance.md:86` 把验收证据与矩阵探针的提交写成「待提交」，但该文档与探针**就在** `bdd27da` 里（`git show --stat bdd27da`）。
- 计划与矩阵称「67 接口」，实测 `/api/` 路由×方法 = **64**；67 是探针行数（`nodes.get`/`nodes.get.hidden`、`nodes.children`/`.hidden`、`search`/`search.hidden` 等共用同一路由）。
- `acceptance.md:36` 的「P10-017 复核方式 = `frontend/src/views/RecycleBinView.vue`」是代码路径而非测试，与同表其它行格式不一致。
- **证据**：EV-18。

### P11-016（P3）`X-Request-Id` 只在 500 响应出现，未纳入 CORS 暴露头

- **实测**：`GET /api/_test_boom` → 有 `X-Request-Id`；成功响应（含二进制下载、`/spa-ok`）→ 无该头；`backend/app.py:_init_extensions` 的 `expose_headers` 只有 `Authorization`。
- **评估**：P10-014 只要求 500 可定位，因此不算缺陷；但“全链路 request_id 关联”仍是断的（4xx 与成功请求无 ID，前端也无法读 500 的头）。建议后续统一：所有响应回写 `g.request_id`，并加入 `expose_headers`。
- **证据**：EV-5。

### P11-017（P3）附件下载忽略路径中的 `row_id`

- **实测**：`GET /api/tables/{table}/rows/999999/attachments/{att}/download` → 200 并返回文件（`attachment_file` 只校验 `table_meta_id`）。
- **评估**：授权粒度是表级，因此不构成越权；但 URL 语义不自洽（路径里的行号被忽略），会给前端缓存/审计留下误导。
- **建议**：校验 `attachment.row_id == row_id`，不匹配返回 404。
- **证据**：EV-7。

---

## 四、回归风险清单

| ID | 风险 | 触发点 | 建议 |
| --- | --- | --- | --- |
| R-1 | 统一门控让**管理员也无法**通过表/文档/节点接口读取软删除节点（`assert_node_visible` 先判 deleted，admin 在之后才放行） | `backend/services/acl.py:244-247` | 明确是否符合预期：回收站外“已删除即不存在”一般是期望行为，但需写进规格，避免运维排查时找不到入口 |
| R-2 | `Exception` 兜底会把**编程错误**变成 200/500 JSON，测试中不再“炸出来” | `backend/errors.py:62`；pytest 无“禁止 500”的全局断言 | 建议在 `tests/conftest.py` 加全局响应拦截（非白名单 500 直接 fail），否则未来用例可能“绿着掩盖 bug” |
| R-3 | `parse_positive_int` 静默截断 → 前端分页与大表导出行为对不上（导出用 `EXPORT_PAGE_SIZE=200`，列表上限 200 恰好一致，改动其一会静默错位） | `backend/utils/params.py:31`、`services/table_export.py:19` | 收敛为一个常量，并在超限时返回 400 或提示 |
| R-4 | 彻底删除表时“先删附件文件、后 drop 物理表、再删元数据”，drop 失败会留下指向已删文件的记录 | `backend/services/recycle_bin.py:purge_table_nodes` | 先 drop 物理表并 flush 成功后再删文件，或用“标记—后台清文件”两阶段 |
| R-5 | 保密门控改为 404 后，前端多处按 403 写的文案（“没有访问权限”）会显示成“不存在” | 前端 `catch` 分支 | 校验 404/403 分流文案，别让用户以为数据丢了 |
| R-6 | E2E 独立库后，业务库的 schema 漂移（历史遗留表/字段）不再被 E2E 覆盖 | `playwright.config.js` + `run_e2e_server` | 上线前对业务库跑一次只读 schema 体检（已有 `test_schema_cleanup`，需手动执行） |
| R-7 | 审批批准即使已存在 ≥view 授权也会写 `node.acl.grant`，审计出现“无变更的授权记录” | `backend/services/access_requests.py:171` | 加“是否真的变更”判定，或 detail 标注 `noop: true` |
| R-8 | 探针/E2E 文件与业务 uploads 共用目录（P11-003）+ 探针备份业务库（P11-004），长期污染与敏感数据落盘 | 见 P11-003 / P11-004 | 先修 `UPLOAD_FOLDER` 取值来源，再跑任何探针 |
| R-9 | `CategoryView.closeMore` 用 `document.querySelector('.category__actions .button--ghost')` 归还焦点，DOM 结构一变焦点会跑到错误按钮 | `frontend/src/views/CategoryView.vue:414` | 用模板 ref |

---

## 五、未覆盖分支清单

### 5.1 后端（路由级）

- **零覆盖**：`POST /api/auth/logout`。
- **仅 service 层覆盖（路由层无测试）**：`GET /api/access-requests/mine`、`GET /api/admin/access-requests`、`POST /api/admin/access-requests/<id>/review`、`POST /api/notifications/read-all`。
- **已确认覆盖较好的分支（抽样核对，避免误列）**：行更新 409 冲突（`test_row_conflict_returns_409`）、附件 413（`test_save_attachment_rejects_oversize`）、PDF 新版本/回滚拒绝（`test_pdf_new_version_rejected_by_api`）、导入重复 409 与 `allow_duplicates`、彻底删除 `confirm_name` 不匹配、恢复时父节点已删 409、越权改名 403、保密祖先 404。
- **边界未测**：`page_size` 超上限的语义（P11-011）、`sort_dir` 非 `asc/desc` 的取值、`f_*` 筛选作用在非文本列（返回 400，无测试）、`is_confidential` 由 true 改 false 后子树缓存/可见性回归、`move_node` 后继承权限重算（规格 4.2 规则 5）是否有测试（未检出对应用例名）。

### 5.2 前端

- `src/views/TableView.vue`：**无任何单测**；`canEdit`（新增行/导入数据）、`canManage`（字段设计菜单）、附件面板传参三处门控全靠 E2E 间接覆盖。
- `src/layouts/AppLayout.vue`：无单测；侧栏“+ 新建”管理员门控（`SideTree.vue:28`）无断言。
- `src/views/DocumentView.vue`：只测“只读无新版本”，`canManage`（删除/回滚）分支无断言。
- `src/views/LoginView.vue` / `RegisterView.vue`：视图层无测试（仅 store/ api client 有）。
- 390px 相关：AdminUsersView / RecycleBinView 的 `@media (max-width:767px)` **无任何断言能力**（jsdom 不算布局），见 P11-007。
- `CategoryView` 菜单 ESC / 焦点归还：无测试（P11-007）。
- `TableDesigner` 有损转换被拒：无测试（P11-007）。

### 5.3 断言强度

- 无断言用例：**0**（原 7 个已补，AST 扫描确认）。
- 区间断言 2 处（P11-010）。
- 只断言业务字段但不校验副作用：如 `test_manager_can_review_own_subtree` 只断言 `status=='approved'`，不断言 ACL 行是否生成（授权副作用由另一用例覆盖，风险可控）。

---

## 六、文档与流程一致性

| 检查项 | 结论 |
| --- | --- |
| 计划复选框 | 阶段十一计划 `- [ ]` 数量 = **0**，全部勾选 |
| 计划数字 | 314 / 37 / 16-0 skipped 与实测一致；「67 接口」应为 64 路由（P11-015） |
| tag `v0.9-phase11` | 指向 `bdd27da`（=HEAD），含探针、矩阵、验收、计划回写、探针覆盖测试；tag 说明的三项数字与实测一致 |
| 提交信息格式 | 8 个 Task 提交均为 `<type>(<scope>): TaskN <简述>`；`bdd27da`、`13da6ab` 为收尾提交，未附测试数字（`bdd27da` 在标题里写了 `pytest 314 passed`，`13da6ab` 未写），符合 AGENTS.md 但不完全统一 |
| 一 Task 一提交 | 阶段十一为 8 个 Task / 10 个提交（含计划与收尾），无攒批 |
| “文档说做了、代码没做” | 发现 5 处（P11-007 列表：2 个用例不存在、1 个空断言、1 个断言与口径相反、1 个用例缺失）；另有 P11-014（O-001 做了没记、O-005 没做没记） |
| 备份文件引用 | 计划 Task8 引用的 `backups/ds_backup_20261204_122043.zip` 存在（241.1 KB） |
| 旧表清理 | `ds_data` 现 3 张物理表（`t_4f2afe70` / `t_a2aa48f5` / `t_d5e8fa47`），`t_089855fa` 已不存在，O-004 落实 |

---

## 七、结论

### 7.1 阶段十一是否可验收

**可以验收，但需附条件。** 理由：

1. 基线真实：314 pytest / 37 vitest / 16 E2E 0 skipped / build 通过，与文档完全一致；工作区干净、tag 完整。
2. 23 条缺陷中 20 条修复到位且**断言能真正发现回归**（不是“有用例”式通过）；P0 越权路径实测四个 200 全部变 404。
3. 剩余问题集中在两类：**一是我方门控引入的新回归（P11-001）**，**二是验证链条上的假绿（P11-007/P11-006/P11-010）**，没有新的越权或数据破坏性缺陷。

因此建议：**视为“功能可验收、证据需补强”**，把 P11-001 与 P11-002 作为验收后的第一优先项，而不是回滚阶段十一。

### 7.2 是否具备进入下一阶段开发的条件

**不具备（阻塞在 2 项）。**

| 阻塞项 | 级别 | 为什么阻塞 | 解除条件 |
| --- | --- | --- | --- |
| **P11-001** 保密子树“仅继承 view”被误伤 | P1 | 门控口径与规格 4.2 规则 1、与自家树裁剪不一致；会让合法用户“看得见、点不开”，二期一旦按分类树交付权限就会立刻暴露 | 要么把 `confidential_visible_ancestors` 改为按**有效权限**判定并补“外层继承 view”用例；要么把“保密节点必须直接授权”写进规格并同步修正 `build_tree` |
| **P11-002** E2E/清理脚本无业务库保护 | P1 | 不可逆操作（`DROP DATABASE` / 物理删节点与物理表），一行环境变量即可触发；二期会继续用这套 E2E 基座 | 两个脚本加入库名校验（拒绝 `ds_system`/`ds_data`、要求 `_e2e` 后缀），节点清理改为白名单/创建者过滤，并补一条“指向业务库时拒绝启动”的用例 |

非阻塞但建议在下一个阶段首个 Task 一起处理：P11-003 / P11-004（探针与上传目录、备份目录的隔离）、P11-005（403/404 语义）、P11-007（补 5 条真实前端断言）、P11-008（E2E 清理前缀）。

---

## 八、观察项（不计入缺陷编号）

| ID | 现象 | 说明 |
| --- | --- | --- |
| O-R1 | `_require_batch_manage` 只要有一个根节点通过就放行整批 | 当前 API 每次删除只产生单根批次（`soft_delete_subtree` 单入口），因此不可达；若将来支持“多根批次合并”会变成越权 |
| O-R2 | `content_disposition` 对“纯中文且无扩展名”的文件回退名统一为 `download`（无扩展名） | 与计划“无扩展名时回退 `download.ext`”一致；对无扩展名文件无法推断类型，属合理 |
| O-R3 | 语法边界：`page=１`（全角）被 `int()` 接受 | 见 P11-011 |
| O-R4 | 非 `/api/` 路径的 HTTPException 仍返回 Werkzeug 英文 HTML；未捕获异常却返回 JSON | 文案策略“双轨”，对 SPA 静态资源通常可接受 |
| O-R5 | 500 处理器里的 `db.session.rollback()` 若在数据库不可用时自身抛错，会退化为 Werkzeug 500 | 未能稳定复现（需停库），仅记录 |
| O-R6 | `git log` 中 `bdd27da` 之前的备份文件 `ds_backup_20261204_145342.zip` 等由历史运行产生 | 属运行产物，`backups/` 已 gitignore |
| O-R7 | 本轮探针运行产生了 56 个 `backend/uploads` 文件与 1 个业务库备份 zip | 已在复核结束时删除（详见证据 EV-16），工作区恢复原状 |
