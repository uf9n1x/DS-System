# 阶段十 Review 证据附录

- 日期：2026-12-04
- 说明：所有探测脚本位于 `%TEMP%`，执行后删除；探测库为一次性 `ds_system_p10probe` / `ds_data_p10probe`，未写 `ds_system` / `ds_data`。

## 基线

### E-000 基线命令输出

```text
$ git status --porcelain=v1
（空）

$ .\.venv\Scripts\python.exe -m pytest -q
281 passed in 113.14s (0:01:53)

$ npm run test:unit
Test Files  10 passed (10)
Tests       29 passed (29)

$ $env:DS_ADMIN_PASSWORD=***; npx playwright test
PASS (15) FAIL (0) skipped (1)
Time: 19706ms
```

## R1 权限矩阵

### E-001 保密祖先 + 子节点单独授权越权

探测脚本：`%TEMP%\p10_r1_probe3.py`（已删除）

关键输出（原样摘录）：

```text
grant_table 201 grant_doc 201
ro tree 200 {"tree": [{"children": [], "depth": 1, "id": 1, "is_confidential": false, "name": "P10根", "node_type": "category", "parent_id": null, "permission": null, "restricted": true, "sort_order": 0}]}
ro table detail 200 {"table": {..., "display_name": "P10保密表-1796353760", ..., "permission": "view", ...}}
ro table rows 200 {"rows": [{..., "f_1": "绝密行", "id": 1}], "total": 1}
ro doc detail 200 {"document": {..., "current_version": {"content_text": "绝密正文", ...}, "permission": "view", "title": "P10保密文档-1796353760", ...}}
ro doc download 200 null
ro doc preview 200 null
ro search 200 {"categories": [], "documents": [], "keyword": "绝密", "tables": [], "total": 0}
ro restricted 200 {"nodes": [{"id": 1, "name": "P10根", "node_type": "category", "parent_id": null, "restricted": true}]}
```

解读：树、搜索、受限列表都把保密子树隐藏了，但表/文档接口仍按“子节点直接授权”放行，形成可复现的越权读取。

### E-002 根分类页对普通用户展示“新建分类”

代码位置：

```text
frontend/src/views/CategoryView.vue:141-150
  if (route.params.nodeId === 'root') {
    node.value = {
      id: null,
      name: '全部资料',
      node_type: 'category',
      permission: 'manage',   // 硬编码
      children: treeStore.tree,
    }
  }

frontend/src/views/CategoryView.vue:12-17
  <template v-if="isRoot">
    <button ... @click="createRootCategory">新建分类</button>
  </template>
```

后端对照（`backend/services/nodes.py:create_node`）：

```text
if parent_id is None:
    if user.role != 'admin':
        raise ApiError('只有管理员可以创建根分类', 403)
```

说明：前端根页固定 `permission='manage'`，`isRoot` 分支不检查角色，因此普通用户必然看到按钮；提交时被后端 403 拒绝。

### E-003 整数 0/1 变布尔

探测脚本：`%TEMP%\p10_r2_export.py`（已删除）

```text
list values [(False, 'bool'), (True, 'bool'), (2, 'int')]
xlsx values [(False, 'bool', 'b'), (True, 'bool', 'b'), (2, 'int', 'n')]
zip entries ['R2E表-1796353916_20261204.xlsx']
```

代码位置：

```text
backend/services/field_types.py:serialize_value
  if isinstance(value, int) and value in (0, 1):
      return bool(value)

backend/services/table_rows.py:serialize_field_value
  if field['field_type'] == 'bool':
      return bool(value)
  if field['field_type'] == 'decimal':
      return f'{value:.4f}'
  return serialize_value(value)      # int 落入 0/1 -> bool
```

### E-004 edit 用户重命名文档 403

探测脚本：`%TEMP%\p10_r2_probe.py`（已删除）

```text
ed rename doc 403 {"error": "没有重命名该节点的权限"}
ed edit doc desc 200 {"document": {..., "description": "说明", ...}}
```

调用链：

```text
backend/services/documents.py:rename_document
  node, _ = _require(document, user, 'edit')
  return rename_node(user, node, title)

backend/services/nodes.py:rename_node
  if not permission_at_least(effective_permission(user, node), 'manage'):
      raise ApiError('没有重命名该节点的权限', 403)
```

### E-005 非法分页参数 500

探测脚本：`%TEMP%\p10_r2_probe.py`（已删除）

```text
rows page=abc 500 application/json 167 b'{"error":"The server encountered an internal error ..."}'
notif page abc 500 167 b'{"error":"The server encountered an internal error ..."}'
recycle page abc 500 167 b'{"error":"The server encountered an internal error ..."}'

Traceback (most recent call last):
  File "...\backend\routes\tables.py", line 189, in list_rows_endpoint
    page = int(request.args.get('page', 1))
ValueError: invalid literal for int() with base 10: 'abc'
```

## R2 契约偏差表

| 接口 | 后端实际 | 前端假设 | 影响 |
| --- | --- | --- | --- |
| `GET /api/tables/{id}/rows` | `f_*` 整数 0/1 返回 `false/true` | 按整数渲染 | 表格显示为空，排序/筛选语义失真 |
| `GET /api/tables/{id}/export` | 整数 0/1 写成布尔单元格 | 期望数字列 | 业务 Excel 无法求和 |
| `PUT /api/documents/{id}` | `title` 需 `manage`，`description` 需 `edit` | `canEdit` 即可改名 | 菜单可见、点击 403 |
| 分页参数 | 非数字直接 500 | 期望 400 文案 | 前端只显示通用错误 |
| `GET /api/tables/{id}/rows?page=0` | 返回 `page: 0`，数据仍按第 1 页 | 期望 page 至少为 1 | 页码显示与实际不一致 |
| `GET /api/tables/{id}/export?format=csv` | `Content-Type: text/csv; charset=utf-8; charset=utf-8` | 单次 charset | 头部重复，虽可解析但不规范 |
| `GET /api/nodes/{id}/acl/explain` | 无权限用户也返回 200 与祖先节点名 | 期望仅授权用户可见 | 泄露受限节点名称与层级（见观察项 O-001） |
| `_created_at` / `updated_at` | 行数据用 `YYYY-MM-DD HH:MM:SS`，节点/文档用 ISO `T` | 多处 `slice(0,16).replace('T',' ')` | 目前两种都能截断，暂无可见错误 |

## R3 交互分支

### E-006 分类菜单 ESC 不关闭

探测脚本：`%TEMP%\p10_r3_ui.mjs`（已删除）

```json
{ "name": "category-menu-escape", "opened": true, "stillOpenAfterEsc": true }
{ "name": "category-menu-outside", "closedAfterOutside": true }
```

代码位置：

```text
frontend/src/views/CategoryView.vue:34-47
  <div v-if="moreOpen" class="category__menu" role="menu">
    ... 无 @keydown.esc

对照 frontend/src/views/DocumentView.vue:26-35
  <div v-if="moreOpen" class="document__menu" role="menu">  （同样缺少，但按钮上有 @keydown.esc）

对照 frontend/src/components/TopBar.vue:73-78
  <div ... role="menu" @keydown.esc="menuOpen = false">
```

### E-007 只读附件面板仍可上传/删除

探测脚本：`%TEMP%\p10_r3_ui.mjs`（已删除）

```json
{
  "name": "readonly-attachment-panel",
  "uploadVisible": true,
  "deleteVisible": true,
  "downloadVisible": true
}
{
  "name": "readonly-attachment-upload-click",
  "fileChooserOpened": true
}
```

代码位置：

```text
frontend/src/views/TableView.vue:126-147
  <button ... class="attachment-panel__remove" @click="removeAttachment(item)">删除</button>
  ...
  <label class="attachment-panel__upload">
    上传附件
    <input type="file" class="sr-only" @change="uploadAttachment" />
  </label>
（没有 v-if="canEdit"）
```

### E-008 普通 manage 用户授权面板为空

探测脚本：`%TEMP%\p10_r3_ui.mjs`（已删除）

```json
{
  "name": "nonadmin-acl-panel",
  "panelVisible": true,
  "toasts": [],
  "emptyDirect": true
}
```

同次探测中对管理员接口的响应（与真实后端一致）：

```text
GET /api/admin/users  -> 403 {"error":"只有管理员可以管理用户"}
GET /api/admin/groups -> 403 {"error":"只有管理员可以管理用户组"}
```

代码位置：

```text
frontend/src/components/AclPanel.vue:63-72
  const [userResponse, groupResponse] = await Promise.all([
    adminApi.users(),
    adminApi.groups(),
  ])

backend/routes/admin_users.py:_require_admin
backend/routes/admin_groups.py:_require_admin
```

### E-009 搜索结果 XSS 已正确转义（回归通过）

```json
{
  "name": "search-xss",
  "injected": false,
  "imgCount": 0,
  "text": "<img src=x onerror=\"window.__xss=1\">正文"
}
```

### E-010 表格错误态有重试入口（回归通过）

```json
{
  "hasRetryButton": 1,
  "hasErrorText": true,
  "hasEmptyText": false,
  "dataTableError": 1,
  "body": "... 服务器开小差了 ... 重试 ..."
}
```

## R4 二进制链路

### E-011 含附件字段的表导入失败

探测脚本：`%TEMP%\p10_r4b_probe.py`（已删除）

```json
{
  "import_attachment_table": {
    "status": 400,
    "body": { "error": "缺少列：附件" }
  }
}
```

对照同一脚本中无附件字段的表：

```json
"import_first": { "status": 200, "body": { "imported": 2, "duplicate_rows": 0 } }
"import_duplicate": { "status": 409, "body": { "detail": { "duplicate_rows": 2 } } }
"import_allow_duplicate": { "status": 200, "body": { "imported": 2 } }
```

### E-012 中文下载 ASCII 回退名为空

```text
txt_download  disposition = attachment; filename=".txt"; filename*=UTF-8''%E4%B8%AD%E6%96%87%E8%AF%B4%E6%98%8E.txt
pdf_download  disposition = attachment; filename=".pdf"; filename*=UTF-8''%E4%B8%AD%E6%96%87%E6%8A%A5%E5%91%8A.pdf
docx_download disposition = attachment; filename=".docx"; filename*=UTF-8''%E4%B8%AD%E6%96%87%E6%96%B9%E6%A1%88.docx
png_download  disposition = attachment; filename=".png"; filename*=UTF-8''%E4%B8%AD%E6%96%87%E6%88%AA%E5%9B%BE.png
attachment    disposition = attachment; filename=".txt"; filename*=UTF-8''%E4%B8%AD%E6%96%87%E9%99%84%E4%BB%B6.txt
```

导出（走 `content_disposition`）：

```text
ascii_header_repr = 'attachment; filename="R4B___-1796354257_20261204.xlsx"; filename*=UTF-8\'\'R4B%E6%99%AE%E9%80%9A%E8%A1%A8...'
```

### E-013 重复 charset

```text
export_csv.type = text/csv; charset=utf-8; charset=utf-8
txt_preview_repr.content_type = 'text/plain; charset=utf-8; charset=utf-8'
```

### E-014 二进制链路通过项（回归）

```text
txt/pdf/docx/png preview -> 200，类型正确，长度与源文件一致
xlsx preview -> 400 {"error":"该文件类型不支持在线预览，请下载查看"}   （符合规格）
export_xlsx -> 200，4 行（3 数据 + 表头）
export_csv -> 200，BOM=true
export_zip（含附件）-> 200，entries = ["R4B附件表-...xlsx", "row_1/中文附件.txt"]
doc_reject .doc -> 400 白名单提示
pdf new version -> 400 "PDF 文档不可上传新版本"
pdf rollback -> 400 "PDF 文档不可回滚生成新版本"
oversize 101MB -> 413
import_bad -> 400，error_count=1，report_len=7356，row_total_after=0（全有或全无成立）
```

## R5 数据一致性与 DDL

### E-015 彻底删除表后附件文件残留

探测脚本：`%TEMP%\p10_r5_probe.py`（已删除）

```json
"before_delete": { "row_count_meta": 1, "actual_rows": 1, "file_exists": true }
"restore": { "status": 200, "restored_count": 2, "rows_after": 1, "row_count_meta_after": 1 }
"restore_db": { "attachment_rows": 1, "meta_row_count": 1 }
"purge": { "status": 200, "body": { "purged_count": 2 }, "file_exists_after": true }
"purge_db": { "attachment_rows": 0 }
```

### E-016 审批批准未写 ACL 授权审计

同一探测的审计动作集合（含审批前后操作）：

```json
"audit_actions": [
  "auth.login", "document.create", "document.download", "document.preview",
  "document.update", "node.acl.grant", "node.create", "node.delete",
  "recycle.purge", "recycle.restore", "table.attachment.download",
  "table.attachment.upload", "table.create", "table.export", "table.row.create"
]
```

说明：`node.acl.grant` 仅来自手工授权；`access_request.review` 批准分支直接写 `NodeAcl`，未追加授权审计。

### E-017 DDL 注释检查（通过）

探测脚本：`%TEMP%\p10_r5_ddl.py`（已删除）

```json
{
 "ds_system": {
  "table_count": 13,
  "tables": ["access_requests","attachments","audit_logs","document_versions",
             "documents","node_acl","nodes","notifications","table_fields",
             "table_meta","user_group_members","user_groups","users"],
  "missing_table_comments": [],
  "missing_column_comments": [],
  "unexpected_tables": [],
  "missing_model_tables": []
 },
 "ds_data": {
  "table_count": 4,
  "tables": ["t_089855fa","t_4f2afe70","t_a2aa48f5","t_d5e8fa47"],
  "missing_table_comments": [],
  "missing_column_comments": []
 }
}
```

说明：`t_089855fa` 为阶段九遗留旧表，已在计划第九节登记为待清理项。

## R6 错误处理与可观测性

### E-018 未捕获异常响应与日志

探测脚本：`%TEMP%\p10_r6_500.py`（已删除）

```json
{
 "status": 500,
 "content_type": "application/json",
 "body": "{\n  \"error\": \"The server encountered an internal error and was unable to complete your request. Either the server is overloaded or there is an error in the application.\"\n}\n",
 "has_request_id": false
}
```

`logs/app.log` 对应片段：

```text
2026-12-04 11:10:56,465 - backend.app - ERROR - Exception on /api/notifications [GET]
Traceback (most recent call last):
  ...
  File "...\backend\services\notifications.py", line 71, in list_notifications
    page = max(int(page or 1), 1)
ValueError: invalid literal for int() with base 10: 'abc'
```

### E-019 405 英文文案

探测脚本：`%TEMP%\p10_r6_probe.py`（已删除）

```json
"wrong_method": [405, { "error": "The method is not allowed for the requested URL." }]
```

### E-020 会话链路通过项（回归）

```json
"login_admin_1": 200,
"login_admin_2": 200,
"old_token_after_second_login": [401, { "error": "登录已失效，请重新登录" }],
"new_token": [200, ["tree"]],
"no_token": [401, { "error": "未登录或令牌缺失" }],
"bad_token": [401, { "error": "令牌无效" }],
"unknown_route": [404, { "error": "接口不存在" }],
"health": { "status": "healthy", "checks": { "db": "ok", "tables": "ok",
  "uploads": "ok", "backups": "ok", "mysqldump": "ok", "legacy_tables": [] } }
```

### E-021 前端 console 残留清单

```text
frontend/src/views/LoginView.vue:97        console.error('登录失败:', requestError)
frontend/src/views/RegisterView.vue:97     console.error('注册失败:', requestError)
frontend/src/store/auth.js:74              console.error('登出失败:', error)
frontend/src/components/NotificationBell.vue:28  store.load().catch(() => {})
frontend/src/views/DocumentView.vue:127    catch { previewUrl.value = '' }   （静默忽略预览失败）
frontend/src/composables/useSessionWatch.js:22  catch { /* 401 已统一处理 */ }
```

说明：登录/注册/登出的 `console.error` 仅调试用途，不算缺陷；预览失败静默会与 P10-014 一起在阶段十一收敛。

## R7 视觉与信息密度

### E-022 四档截图与溢出扫描

探测脚本：`%TEMP%\p10_r7_shots.mjs`（截图目录 `%TEMP%\p10_r7_shots`，跑完删除）

```text
宽度：1440 / 1024 / 768 / 390
页面：login, category-root, category, table, designer, document, search,
      recycle-bin, audit, users, groups, requests, my-requests,
      notifications, change-password（共 15 页 × 4 档 = 60 张）
横向溢出：0 页（所有页面 scrollWidth == clientWidth）
```

390px 用户管理行的实测矩形（`%TEMP%\p10_r7_measure.mjs`）：

```json
{
 "width": 390,
 "rects": {
  "row": { "width": 330, "height": 60 },
  "parts": [
   { "selector": ".user-row__avatar", "x": 46, "width": 18, "height": 32 },
   { "selector": ".user-row__main", "x": 76, "width": 0, "height": 41 },
   { "selector": ".user-row__role", "x": 88, "width": 44, "height": 20 },
   { "selector": ".user-row__actions", "x": 194, "width": 150, "height": 28,
     "opacity": "0" }
  ],
  "name": "admin",
  "nameScrollWidth": 41,
  "nameClientWidth": 0,
  "roleText": "管理员"
 }
}
```

### E-023 回收站窄屏按钮换行

截图：`%TEMP%\p10_r7_shots\390-recycle-bin.png`

观察：`恢复` 显示为两行“恢/复”，`彻底删除` 显示为“彻底删/除”；同一行 `.batch-card` 未设窄屏断点。

### E-024 点击区域统计（参考）

```text
各页 <44px 的可交互元素数量（390px）：
login 1；category-root 12；category 17；table 25；designer 19；
document 12；search 10；recycle-bin 10；audit 13；users 19；
groups 11；requests 10；my-requests 8；notifications 10
```

说明：多数为顶栏 40px 图标按钮、侧栏 32px 折叠按钮、表格内 24–32px 文本按钮。桌面端可接受；移动端建议在阶段十一统一提升到 44px 触控区，本轮仅登记为观察项 O-002。

## R8 测试有效性

### E-025 E2E 审批用例静默跳过

探测脚本：`%TEMP%\p10_r8_skip.py`（已删除）

```json
{
 "status": 409,
 "body": { "error": "已拥有该节点的访问权限，无需申请" },
 "e2e_would_skip": true
}
```

E2E 基线输出：

```text
PASS (15) FAIL (0) skipped (1)
```

### E-026 E2E 残留数据（业务库只读查询）

```text
e2e_users: 44 条，全部 status='disabled'，用户名形如 e2eusermx7elbzm
e2e_groups: 25 条，组名形如 E2E组-mx8al7bc
e2e_nodes: 0 条（节点已在 afterAll 清理）
nodes_total: 10
```

### E-027 后端断言强度统计

探测脚本：`%TEMP%\p10_r8_audit.py`（已删除）

```json
{
 "stats": { "ok": 217, "status-only": 44, "no-assert": 7 },
 "detail": [
  { "file": "test_access_requests.py", "test": "test_submit_requires_reason", "kind": "status-only" },
  { "file": "test_attachments.py", "test": "test_save_attachment_rejects_non_attachment_field", "kind": "no-assert" },
  { "file": "test_nodes_api.py", "test": "test_confidential_ancestor_blocks_granted_grandchild_api", "kind": "status-only" },
  { "file": "test_table_rows.py", "test": "test_list_rows_rejects_unknown_sort_field", "kind": "no-assert" }
 ]
}
```

### E-028 测试缺口清单

| 缺口 | 对应缺陷/风险 | 建议用例 |
| --- | --- | --- |
| 保密祖先 + 子表/子文档直接授权 | P10-001 | `test_confidential_ancestor_blocks_table_and_document_access` |
| 整数 0/1 序列化与导出 | P10-003 | `test_int_zero_one_stays_integer`、`test_export_int_zero_one_numeric` |
| edit 用户重命名文档 | P10-004 | `test_edit_user_can_rename_document` |
| 非法分页参数 | P10-005 | `test_invalid_page_returns_400` |
| 只读附件面板写入口 | P10-007 | `test_readonly_attachment_panel_hides_write` |
| 非管理员授权主体列表 | P10-008 | `test_manage_user_can_list_principals` |
| 含附件字段表导入 | P10-009 | `test_import_ignores_attachment_column` |
| 彻底删除附件文件 | P10-012 | `test_purge_table_removes_attachment_files` |
| 审批产生 ACL 审计 | P10-013 | `test_approve_access_request_writes_acl_audit` |
| 未捕获异常请求 ID | P10-014 | `test_unhandled_exception_returns_request_id` |
| E2E 审批链路 | P10-018 | `e2e: request → approve → visible` |
| E2E 清理 | P10-019 | `e2e cleanup leaves no residue` |

### E-029 63 接口 × 8 角色权限矩阵

探测脚本：`%TEMP%\p10_matrix.py`（已删除），探测库 `ds_system_p10probe` / `ds_data_p10probe`。

角色说明：

- `admin`：管理员
- `mgr`：开放分类 `manage`
- `ed`：开放分类 `edit`
- `ro`：开放分类 `view`
- `none`：无任何授权
- `hidden`：仅能触达保密子树、无授权
- `pending`：待审核（无法登录，记 `N/A`）
- `disabled`：已停用（无法登录，记 `N/A`）

状态码含义：`200/201` 允许；`400` 参数错误；`401` 未登录/令牌失效；`403` 有身份但无权限；`404` 不存在或因保密隐藏；`409` 冲突；`405` 方法不允许；`N/A` 无法登录。

| 接口 | admin | mgr | ed | ro | none | hidden | pending | disabled |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| auth.health | 200 | 200 | 200 | 200 | 200 | 200 | 200 | N/A |
| auth.me | 200 | 200 | 200 | 401 | 200 | 200 | 200 | N/A |
| admin.backup.get | 200 | 403 | 403 | 401 | 403 | 403 | 403 | N/A |
| admin.groups.get | 200 | 403 | 403 | 401 | 403 | 403 | 403 | N/A |
| admin.users.get | 200 | 403 | 403 | 401 | 403 | 403 | 403 | N/A |
| admin.audit | 200 | 403 | 403 | 401 | 403 | 403 | 403 | N/A |
| access.request.mine | 200 | 200 | 200 | 401 | 200 | 200 | 200 | N/A |
| admin.access.list | 200 | 200 | 403 | 401 | 403 | 403 | 403 | N/A |
| doc.get | 200 | 200 | 200 | 401 | 403 | 403 | 403 | N/A |
| doc.download | 200 | 200 | 200 | 401 | 403 | 403 | 403 | N/A |
| doc.preview | 200 | 200 | 200 | 401 | 403 | 403 | 403 | N/A |
| nodes.tree | 200 | 200 | 200 | 401 | 200 | 200 | 200 | N/A |
| nodes.restricted | 200 | 200 | 200 | 401 | 200 | 200 | 200 | N/A |
| nodes.acl.explain | 200 | 200 | 200 | 401 | 200 | 200 | 200 | N/A |
| nodes.acl.panel | 200 | 200 | 403 | 401 | 403 | 403 | 403 | N/A |
| nodes.get | 200 | 200 | 200 | 401 | 200 | 200 | 200 | N/A |
| nodes.children | 200 | 200 | 200 | 401 | 403 | 403 | 403 | N/A |
| nodes.acl.get | 200 | 200 | 403 | 401 | 403 | 403 | 403 | N/A |
| notifications.get | 200 | 200 | 200 | 401 | 200 | 200 | 200 | N/A |
| recycle.list | 200 | 200 | 200 | 401 | 200 | 200 | 200 | N/A |
| search | 200 | 200 | 200 | 401 | 200 | 200 | 200 | N/A |
| tables.get | 200 | 200 | 200 | 401 | 403 | 403 | 403 | N/A |
| rows.list | 200 | 200 | 200 | 401 | 403 | 403 | 403 | N/A |
| tables.export | 200 | 200 | 200 | 401 | 403 | 403 | 403 | N/A |
| attachments.list | 200 | 200 | 200 | 401 | 403 | 403 | 403 | N/A |
| attachments.download | 200 | 200 | 200 | 401 | 403 | 403 | 403 | N/A |
| auth.register | 201 | 201 | 201 | 201 | 201 | 201 | 201 | N/A |
| auth.change-password | 200 | 200 | 200 | 401 | 200 | 200 | 200 | N/A |
| nodes.post | 201 | 201 | 403 | 401 | 403 | 403 | 403 | N/A |
| nodes.put | 200 | 200 | 403 | 401 | 403 | 403 | 403 | N/A |
| nodes.acl.post | 201 | 201 | 403 | 401 | 403 | 403 | 403 | N/A |
| nodes.acl.delete | 200 | 404 | 403 | 401 | 403 | 403 | 403 | N/A |
| tables.create | 201 | 201 | 403 | 401 | 403 | 403 | 403 | N/A |
| tables.put | 200 | 409 | 403 | 401 | 403 | 403 | 403 | N/A |
| rows.create | 201 | 201 | 201 | 401 | 403 | 403 | 403 | N/A |
| rows.update | 200 | 409 | 409 | 401 | 403 | 403 | 403 | N/A |
| attachments.upload | 201 | 201 | 201 | 401 | 403 | 403 | 403 | N/A |
| doc.put | 200 | 200 | 200 | 401 | 403 | 403 | 403 | N/A |
| doc.content.put | 200 | 200 | 200 | 401 | 403 | 403 | 403 | N/A |
| doc.version.post | 201 | 201 | 201 | 401 | 403 | 403 | 403 | N/A |
| access.request.create | 409 | 409 | 409 | 401 | 201 | 201 | 201 | N/A |
| admin.access.review | 404 | 404 | 404 | 401 | 404 | 404 | 404 | N/A |
| admin.groups.post | 201 | 403 | 403 | 401 | 403 | 403 | 403 | N/A |
| admin.groups.put | 200 | 403 | 403 | 401 | 403 | 403 | 403 | N/A |
| admin.users.post | 201 | 403 | 403 | 401 | 403 | 403 | 403 | N/A |
| admin.users.put | 200 | 403 | 403 | 401 | 403 | 403 | 403 | N/A |
| admin.backup.post | 201 | 403 | 403 | 401 | 403 | 403 | 403 | N/A |
| notifications.read | 404 | 404 | 404 | 401 | 404 | 404 | 404 | N/A |
| notifications.read_all | 200 | 200 | 200 | 401 | 200 | 200 | 200 | N/A |
| doc.create | 201 | 201 | 403 | 401 | 403 | 403 | 403 | N/A |
| doc.rollback | 201 | 201 | 403 | 401 | 403 | 403 | 403 | N/A |
| tables.import | 400 | 400 | 400 | 401 | 400 | 400 | 400 | N/A |
| rows.import | 400 | 400 | 400 | 401 | 403 | 403 | 403 | N/A |
| attachments.delete | 200 | 404 | 404 | 401 | 403 | 403 | 403 | N/A |
| recycle.restore | 200 | 404 | 404 | 401 | 404 | 404 | 404 | N/A |
| recycle.purge | 404 | 404 | 404 | 401 | 404 | 404 | 404 | N/A |
| rows.delete | 200 | 404 | 404 | 401 | 403 | 403 | 403 | N/A |
| tables.delete | 200 | 404 | 404 | 401 | 404 | 404 | 404 | N/A |
| doc.delete | 200 | 404 | 404 | 401 | 404 | 404 | 404 | N/A |
| nodes.delete | 200 | 404 | 404 | 401 | 404 | 404 | 404 | N/A |
| nodes.get.hidden | 200 | 404 | 404 | 401 | 404 | 404 | 404 | N/A |
| nodes.children.hidden | 200 | 404 | 404 | 401 | 404 | 404 | 404 | N/A |
| search.hidden | 200 | 200 | 200 | 401 | 200 | 200 | 200 | N/A |

说明：

1. 写操作按角色顺序串行执行，`mgr` 先改结构/改名导致后续 `ed` 出现 409；`mgr` 先删除资源导致后续角色出现 404。这是矩阵脚本的串行副作用，不代表越权。
2. `ro` 出现 401 是矩阵脚本中 `ro` 修改密码后旧令牌失效，属于会话机制正确行为。
3. `none/hidden` 对保密子树详情、子节点均 404，树/搜索/受限列表也不返回，符合规格。
4. `nodes.acl.explain` 对 `none` 返回 200 并包含祖先节点名，见观察项 O-001。
5. `admin.access.list` 对 `mgr` 返回 200 是设计内（`manage` 可审批自己范围内申请）。

### E-030 已修复项复核（e96549a / 239e669）

探测脚本：`%TEMP%\p10_fixed_check.py`（已删除）

```json
{
 "xlsx_export": { "status": 200, "latin1_ok": true, "has_rfc5987": true, "content_length": 4873 },
 "csv_export": { "status": 200, "latin1_ok": true, "has_rfc5987": true, "content_length": 16 },
 "zip_export": { "status": 200, "has_rfc5987": true, "content_length": 4494 },
 "readonly_document": { "status": 200, "permission": "view", "can_edit_text": false, "versions": 1 }
}
```

结论：

- `e96549a`：中文表名导出 xlsx / csv / 含附件 zip 三种格式均 200，`Content-Disposition` 可被 latin-1 编码且带 RFC 5987 文件名，回归通过。
- `239e669`：只读文档详情 `permission=view`、`can_edit_text=false`；E2E“只读用户的文档不出现空更多菜单”通过，回归通过。

## 观察项（不计入缺陷编号）

| ID | 观察 | 依据 |
| --- | --- | --- |
| O-001 | `GET /api/nodes/{id}/acl/explain` 对无权限用户返回 200，并暴露祖先节点名称与层级 | E-029 中 `nodes.acl.explain` 对 `none/hidden` 为 200；响应含 `chain[].node_name` |
| O-002 | 移动端大量可点击元素小于 44px（顶栏 40px、侧栏折叠 32px、表格内文本按钮 24–32px） | E-024 |
| O-003 | `docs/superpowers/plans/README.md` 计划总数已改为 10 份、阶段九已改为 12 任务，原“文档漂移”两条已消除；仅剩阶段九 Task 12 的旧表 `t_089855fa`、搜索无分词、通知无已读时间、缺 nssm 未完成 | 本次读取 README 与 `ds_data` 表清单 |
| O-004 | `ds_data` 仍有 4 张物理表，其中 `t_089855fa` 为阶段九遗留旧表 | E-017 |
| O-005 | 登录/注册/登出保留 `console.error`，预览失败静默吞掉；不影响功能但会增加排障噪声 | E-021 |

### E-031 15 页面 × 8 角色前端走查覆盖表

探测脚本：`%TEMP%\p10_role_pages.mjs`（结果 `%TEMP%\p10_r7_shots\role-pages.json`，跑完删除）

说明：页面按最终路径与页面标记判定；“重定向”表示被全局守卫送回 `/category/root`；“强制改密跳转”表示 `must_change_password` 生效。

| 页面 | admin | mgr | ed | ro | none | hidden | pending | disabled |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| login | 登录页 | 登录页 | 登录页 | 登录页 | 登录页 | 登录页 | 登录页 | 登录页 |
| category-root | 可进入·显示新建分类 | 可进入·显示新建分类 | 可进入·显示新建分类 | 可进入·显示新建分类 | 可进入·显示新建分类 | 可进入·显示新建分类 | 不可登录 | 不可登录 |
| category | 可进入 | 可进入 | 可进入 | 可进入·无更多 | 受限 | 节点不存在 | 不可登录 | 不可登录 |
| table | 可进入·新增行 | 可进入·新增行 | 可进入·新增行 | 可进入·无新增行 | 无权限 | 无权限 | 不可登录 | 不可登录 |
| designer | 可进入 | 可进入 | 可进入 | 可进入（缺陷 P10-021） | 可进入（缺陷 P10-021） | 可进入（缺陷 P10-021） | 不可登录 | 不可登录 |
| document | 可进入·新版本 | 可进入·新版本 | 可进入·新版本 | 可进入·新版本（缺陷 P10-004 关联） | 无权限 | 无权限 | 不可登录 | 不可登录 |
| search | 可进入 | 可进入 | 可进入 | 可进入 | 可进入 | 可进入 | 不可登录 | 不可登录 |
| recycle-bin | 可进入 | 可进入 | 可进入 | 可进入 | 可进入 | 可进入 | 不可登录 | 不可登录 |
| audit | 可进入 | 重定向 | 重定向 | 重定向 | 重定向 | 重定向 | 不可登录 | 不可登录 |
| users | 可进入 | 重定向 | 重定向 | 重定向 | 重定向 | 重定向 | 不可登录 | 不可登录 |
| groups | 可进入 | 重定向 | 重定向 | 重定向 | 重定向 | 重定向 | 不可登录 | 不可登录 |
| requests | 可进入 | 重定向 | 重定向 | 重定向 | 重定向 | 重定向 | 不可登录 | 不可登录 |
| my-requests | 可进入 | 可进入 | 可进入 | 可进入 | 可进入 | 可进入 | 不可登录 | 不可登录 |
| notifications | 可进入 | 可进入 | 可进入 | 可进入 | 可进入 | 可进入 | 不可登录 | 不可登录 |
| change-password | 可进入 | 可进入 | 可进入 | 可进入 | 可进入 | 可进入 | 不可登录 | 不可登录 |

补充：`mustchg` 角色除 `/login` 外全部被重定向到 `/change-password`，符合强制改密设计。

结论：

- `category-root` 对 `mgr/ed/ro/none/hidden` 均显示“新建分类”，与 P10-002 一致。
- `designer` 对 `ro/none/hidden` 均可进入，构成 P10-021。
- `document` 对 `ro` 仍显示“新版本”，与 P10-004 的前端表现一致。

### E-032 只读文档页“新版本”按钮

来源：E-031 的 `ro/document` 行（`marker=显示新版本`），以及代码：

```text
frontend/src/views/DocumentView.vue:14
  <button type="button" class="button pressable button--ghost" @click="uploadVersion">新版本</button>

frontend/src/views/DocumentView.vue:139-142
  function uploadVersion() {
    if (!canEdit.value) return
    ...
  }
```

说明：按钮未按 `canEdit` 渲染，只读用户点击后函数首行直接返回，无任何用户可见反馈。

### E-033 字段设计页类型下拉被禁用

```text
frontend/src/views/TableDesigner.vue:47-55
  <select id="field-type" v-model="activeField.field_type"
          :disabled="Boolean(activeField.id)">
  ...
  <p v-if="activeField.id" class="designer__hint">已有字段的类型不可修改</p>

backend/services/tables.py:23-35
  LOSSY_TRANSITIONS = { ... }
  SAFE_TRANSITIONS = {('int', 'decimal'), ('date', 'datetime'), ...}

backend/services/tables.py:update_table_structure
  if 'field_type' in item:
      _apply_type_change(field, item['field_type'])
```

说明：后端已实现无损转换，前端却完全禁用；`save()` 的 `change_fields` 也未包含 `field_type`。

