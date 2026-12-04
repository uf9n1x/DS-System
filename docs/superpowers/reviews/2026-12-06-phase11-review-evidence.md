# 阶段十一独立复核：证据附录

- 对应结论文件：`docs/superpowers/reviews/2026-12-06-phase11-review.md`
- 复核日期：2026-12-06（环境时钟 2026-12-04，项目文档时序以此为准）
- 执行环境：Windows，PowerShell 7.6.10，`.venv\Scripts\python.exe`（CPython 3.11.14），MySQL 8.0.45，Node/npm（frontend）
- 只读边界：`backend/`、`frontend/`、`tests/` 未做任何改动（`git status --porcelain=v1` 在探针全部结束后仍为空）
- 探针脚本位置（仓库外，一次性）：`%TEMP%\ds_p11rev\{probe.py,probe2.py,probe3.py,spot.py,inherit_confid.py,e2e_residue.py,db_counts.py,assert_scan.py,cov.py}`
- 探针库与清理：

| 库名 | 用途 | 结束状态 |
| --- | --- | --- |
| `ds_system_p11rev` / `ds_data_p11rev` | 本轮自建探针（可见性、错误处理、下载、0/1、改名、主体、审批、继承 view、矩阵抽查） | **已 DROP**（脚本结束即删，最后一个脚本后统一复核 `SHOW DATABASES` 无残留） |
| `ds_system_p11probe` / `ds_data_p11probe` | `backend.scripts.permission_matrix_probe` 复跑 | **已 DROP** |
| `ds_system_e2e` / `ds_data_e2e` | Playwright 两轮 | 保留（E2E 基座库，每轮由 `run_e2e_server` 重建） |
| `ds_system_test` / `ds_data_test` | pytest 基座 | 保留 |
| `ds_system` / `ds_data` | 业务库 | 只读 SELECT，零写入 |

清理最终态：

```text
['ds_data', 'ds_data_e2e', 'ds_data_test', 'ds_system', 'ds_system_e2e', 'ds_system_test']
```

---

## EV-1 基线

```powershell
PS> git status --porcelain=v1
（空）
PS> .\.venv\Scripts\python.exe -m pytest -q
314 passed in 269.95s (0:04:29)
PS> cd frontend; npx vitest run
Test Files  13 passed (13)
     Tests  37 passed (37)
  Duration  2.27s
PS> $env:DS_ADMIN_PASSWORD=<本地值>; npx playwright test
Running 16 tests using 1 worker
  16 passed (27.0s)      # 第 1 轮
  16 passed (27.5s)      # 第 2 轮，均 0 skipped
PS> npm run build
✓ built in 1.30s
```

说明：`DS_ADMIN_PASSWORD` 本地未预设，本轮为 E2E 独立库临时指定（`run_e2e_server` 用它重建 `ds_system_e2e` 管理员），同时显式设置 `E2E_SYSTEM_DB=ds_system_e2e`、`E2E_DATA_DB=ds_data_e2e` 以避免任何指向业务库的可能。

业务库只读基线（`db_counts.py`，仅 SELECT）：

```text
users_like_e2e=0 groups_like_E2E=0 nodes_like_E2E=0 users_total=5 nodes_total=10 table_meta_total=3
```

---

## EV-2 保密可见性（P10-001 复核）

脚本：`probe2.py`（独立 `app_context` + `db.session.remove()`，避免 Flask-SQLAlchemy 会话缓存导致读数失真——第一版探针 `probe.py` 就踩了这个坑，读数不可信，已废弃）。

```text
[1.1_confid_ancestor_child_granted_table]  {"status": 404, "body": {"error": "资料表不存在"}}
[1.2_confid_ancestor_child_granted_rows]   {"status": 404, "body": {"error": "资料表不存在"}}
[1.3_confid_ancestor_export]               {"status": 404, "body": {"error": "资料表不存在"}}
[1.4_confid_ancestor_doc]                  {"status": 404, "body": {"error": "文档不存在"}}
[1.5_confid_ancestor_doc_download]         {"status": 404, "body": {"error": "文档不存在"}}
[1.6_confid_ancestor_doc_preview]          {"status": 404, "body": {"error": "文档不存在"}}
[1.7_confid_ancestor_acl_panel]            {"status": 404, "body": {"error": "节点不存在"}}
[1.8_confid_root_principals_mgr]           {"status": 404, "body": {"error": "节点不存在"}}
[1.9_search_confidential]                  {"status": 200, "hits": 0}
[1.10_confid_ancestor_view_allows_subtree] {"status": 200, "rows": [{... "f_1": "绝密"}]}
```

- 1.1–1.8：原缺陷的 4 个 200 全部反转为 404，且文案与“按不存在处理”一致。
- 1.10：**直接**授予保密祖先 `view` 的用户不被误伤（对应 `test_confidential_ancestor_with_view_still_allows_subtree`）。

代码位置：
- `backend/services/acl.py:225` `assert_node_visible`（deleted → confidential → effective_permission 三段）
- 调用点：`services/tables.py:get_table_meta`、`services/documents.py:_require`、`services/attachments.py:_require_edit/_require_view`、`services/acl_view.py:acl_panel/grant_principals`、`services/recycle_bin.py`、`utils/permissions.py:require_node_permission`

---

## EV-3 新问题 P11-001：仅继承 view 被误伤

脚本：`inherit_confid.py`。数据：根 A（非保密）→ 子 B（`is_confidential=true`）→ 表 T + 文档 D；只授予用户 U **A** 的 `view`。

```text
effective_on_inner= view                     # 按规格 4.2 规则 1，U 对 B 的有效权限就是 view
tree:
- 项目 perm=view
  - 机密项目 perm=view
    - 机密表 perm=view
    - 机密文档 perm=view
node_detail_inner= 404 {'error': '节点不存在'}
children_inner= 404 {'error': '节点不存在'}
table_detail= 404 {'error': '资料表不存在'}
doc_detail= 404 {'error': '文档不存在'}
restricted= 200 {'nodes': []}
```

根因（代码）：`backend/services/acl.py:218-223`

```python
direct = direct_permission_map(user.id, group_ids_for(user.id), ids)
hidden = set()
for node_id in confidential_ids:
    permission = direct.get(node_id)          # ← 只看直接授权
    if not permission_at_least(permission, 'view'):
        hidden.add(node_id)
```

对照：`backend/services/nodes.py:381-385` 的树裁剪用的是 `permissions`（`effective_permission_map` 结果）：

```python
permission = permissions.get(item.id)
if permission is None and item.id in hidden_ids:
    return None
```

→ 同一份请求里“树用有效权限、门控用直接授权”，口径不一致。

最小复现（HTTP 层，任选一种）：

1. 管理员 `POST /api/nodes {parent_id:null, name:"A"}` → 得 `A`；
2. `POST /api/nodes {parent_id:A, name:"B", is_confidential:true}` → 得 `B`；
3. `POST /api/tables {parent_id:B, display_name:"T", fields:[{display_name:"c",field_type:"text"}]}`；
4. `POST /api/nodes/A/acl {principal_type:"user", principal_id:U, permission:"view"}`；
5. U 登录：`GET /api/nodes/tree` 含 B/T；`GET /api/nodes/B` → 404。

`tests/test_confidential_visibility.py:test_confidential_ancestor_with_view_still_allows_subtree` 只在 B 上 `grant(db_session, secret_node, ...)`，因此覆盖不到该路径。

---

## EV-4 软删除与回收站（P10-012、P11-005）

```text
[1.11_deleted_table_admin]                {"status": 404, "body": {"error": "资料表不存在"}}
[1.12_deleted_table_ro]                   {"status": 404, "body": {"error": "资料表不存在"}}
[1.13_deleted_node_admin]                 {"status": 404, "body": {"error": "节点不存在"}}
[1.14_deleted_document_admin]             {"status": 404, "body": {"error": "文档不存在"}}
[1.15_recycle_list_ro]                    {"status": 200, "total": 0}
[1.16_recycle_restore_existing_forbidden] {"status": 403, "body": {"error": "没有权限操作该回收站条目"}}
[1.17_recycle_restore_missing]            {"status": 404, "body": {"error": "回收站条目不存在"}}
[1.18_recycle_purge_existing_forbidden]   {"status": 403, "body": {"error": "没有权限操作该回收站条目"}}
[1.20_recycle_list_ro_confid_hidden]      {"status": 200, "total": 0}
[1.21_recycle_confid_batch_restore_ro]    {"status": 403, "body": {"error": "没有权限操作该回收站条目"}}
```

- 1.16 vs 1.17：**存在的无权批次 = 403，不存在的批次 = 404**，构成存在性 oracle（P11-005/P11-013）。
- 1.21：保密批次同样得到 403，违反规格 15「保密节点按不存在处理」。
- 代码：`backend/services/recycle_bin.py:109-123`（`except ApiError: continue` 把 404 与 403 一视同仁，末尾统一 403）。

P10-012 复核（附件随彻底删除清理）走单元用例：`tests/test_tables_api.py:304 test_purge_table_removes_attachment_files`（断言记录 0 且 `os.path.exists(path) is False`），本轮 pytest 全绿；代码 `backend/services/recycle_bin.py:purge_table_nodes` + `services/attachments.py:purge_attachments_for_table`。

---

## EV-5 错误处理（P10-014、P10-015、P11-016）

```text
[2.1_unhandled_500]            {"status": 500, "has_request_id_header": true,
                                "body": {"error":"服务器内部错误，请稍后重试","request_id":"…"},
                                "leaks_traceback": false}
[2.2_apierror_not_swallowed]   {"status": 404, "body": {"error": "资料表不存在"}}
[2.3_http_405_api]             {"status": 405, "body": {"error": "请求方法不被允许"}}
[2.4_http_405_nonapi]          {"status": 405, "content_type": "text/html; charset=utf-8", "is_json": false}
[2.5_unhandled_500_nonapi]     {"status": 500, "content_type": "application/json", "body": {"error":"…","request_id":"…"}}
[2.6_nonapi_ok_request_id]     {"status": 200, "has_request_id_header": false}
[2.9_binary_download_unauthorized] {"status": 401, "body": {"error": "未登录或令牌缺失"}}
[2.10_unhandled_500_anonymous] {"status": 500, "body": {"error":"…","request_id":"…"}}
```

- `ApiError` 未被吞（2.2 仍是 404 业务文案）：Flask 按异常类型选最specific的处理器，`HTTPException`/`ApiError` 各走自己的 handler。
- 非 `/api/` 路径（`/spa-boom`）的未捕获异常也被改写成 JSON 500（2.5）——对 SPA 静态路由属“格式不一致但可用”。
- `X-Request-Id` 仅在 500 出现（2.6 成功响应无），`backend/app.py:148 expose_headers=["Authorization"]` 未包含它 → P11-016。

二进制响应（EV-7）里同样没有 `X-Request-Id`；确认“覆盖 Content-Disposition 之后” ETag / Content-Length / Range 未被破坏：

```text
[2.7_binary_download_headers] {"status":200, "content_type":"application/octet-stream",
  "content_length":"5", "etag":"\"1796370728.752879-5-1585132823\"",
  "last_modified":"Fri, 04 Dec 2026 07:52:08 GMT", "has_request_id":false,
  "disposition":"attachment; filename=\"____.txt\"; filename*=UTF-8''%E4%B8%AD%E6%96%87%E8%AF%B4%E6%98%8E.txt"}
[2.8_binary_download_range]   {"status":206, "content_range":"bytes 0-1/5", "content_length":"2", "body":"he"}
```

代码：`backend/errors.py:11-19`（HTTP_MESSAGES）、`:43`（ApiError handler）、`:52`（HTTPException handler）、`:62`（Exception 兜底）；`backend/app.py:71-78`（request context）。

---

## EV-6 分页参数（P10-005、P11-011）

```text
[3.1_rows_paging]
 page=0         -> 400 "page 必须大于 0"
 page=-1        -> 400 "page 必须大于 0"
 page=abc       -> 400 "page 必须为整数"
 page=blank     -> 200 page=1 page_size=50
 page=1.5       -> 400 "page 必须为整数"
 page=fullwidth -> 200 page=1 page_size=50        # 全角 １
 page_size=abc -> 400 "page_size 必须为整数"
 page_size=0   -> 400 "page_size 必须大于 0"
 page_size=201 -> 200 page=1 page_size=200        # 静默截断
 page_size=1000-> 200 page=1 page_size=200        # 静默截断
[3.2_notifications_bad_page]   {"status":400,"body":{"error":"page 必须为整数"}}
[3.2_recycle_bad_page]         {"status":400,"body":{"error":"page 必须为整数"}}
[3.2_audit_bad_page]           {"status":400,"body":{"error":"page 必须为整数"}}
[3.2_access_requests_bad_page] {"status":400,"body":{"error":"page 必须为整数"}}
```

代码：`backend/utils/params.py:5-33`（clamp 在 `:31`）；调用点 `routes/tables.py:190-192`、`routes/audit.py:21-24`、`services/notifications.py:72-73`、`services/recycle_bin.py:138-139`、`services/access_requests.py:87-88`。

附：`GET /api/tables/{id}/rows?f_2=0`（对 int 列做文本搜索）→ 400 `字段"整数"不支持文本搜索`，属设计内（`services/table_rows.py:177-178` 只允许 text/textarea/select）。

---

## EV-7 下载与响应头（P10-010、P10-011、P11-017）

```text
[4.1_doc_download_cn]        attachment; filename="____.txt"; filename*=UTF-8''%E4%B8%AD%E6%96%87%E8%AF%B4%E6%98%8E.txt
[4.2_attachment_noext]       attachment; filename="download";   filename*=UTF-8''%E4%B8%AD%E6%96%87%E6%8A%A5%E5%91%8A
[4.2_attachment_quote]       attachment; filename="ab.txt";     filename*=UTF-8''a%22b.txt
[4.2_attachment_backslash]   attachment; filename="xy.txt";     filename*=UTF-8''x%5Cy.txt
[4.3_export_xlsx]            attachment; filename="____20261204.xlsx"; filename*=UTF-8''…xlsx
                             Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet
[4.4_export_csv]             Content-Type: text/csv; charset=utf-8        （charset 计 1 次）
[4.5_text_preview]           Content-Type: text/plain; charset=utf-8      （charset 计 1 次），inline; filename="____.txt"
[4.6_attachment_wrong_row_id]{"status": 200, "disposition": "attachment; filename=\"ab.txt\"; …"}   # row_id=999999 仍可下载
```

- 四种文件名（中文带扩展名 / 纯中文无扩展名 / 含引号 / 含反斜杠）回退名均非空且不含非法字符（P10-010 ✅）。
- CSV / txt 预览 `Content-Type` 只含一个 `charset`（P10-011 ✅，`services/table_export.py:205`、`routes/documents.py:207`）。
- `row_id` 未校验 → P11-017（`services/attachments.py:attachment_file` 只校验 `table_meta_id`）。

---

## EV-8 0/1 与布尔（P10-003、P10-009）

列表（`probe2.py`）：

```text
[5.1_rows_int_bool] {"int": [[0,"int"],[1,"int"],[2,"int"]], "bool": [[true,"bool"],[true,"bool"],[true,"bool"]]}
```

xlsx（`probe3.py`，注意列顺序为 文本/整数/布尔）：

```text
[v3.1_export_header_order] ["文本","整数","布尔"]
[v3.2_export_int_cells]    [[0,"n"],[1,"n"],[2,"n"]]
[v3.3_export_bool_cells]   [[true,"b"],[false,"b"],[true,"b"]]
```

导入去重与导入后回读：

```text
[v3.4_import_duplicate_exact]  {"status":409,"body":{"detail":{"duplicate_rows":1},"error":"检测到 1 行与表内已有数据重复，请确认是否继续"}}
[v3.5_import_duplicate_allowed]{"status":200,"body":{"duplicate_rows":1,"imported":2,"skipped":0}}
[v3.6_rows_after_import]       [{"f_1":"甲","f_2":[0,"int"],"f_3":[true,"bool"]}, …]
```

含附件字段导入（P10-009）由单元用例覆盖并通过：`tests/test_table_import.py:235 test_import_table_with_attachment_field_ignores_attachment_column`、`:252 test_import_table_missing_text_column_still_fails`；代码 `services/table_import.py:221-225`（缺列排除 attachment）、`:236`（跳过附件列）。

全仓搜索确认 `int → bool` 猜测已清除（仅保留输入侧 `_to_int` 对 bool 入参转 0/1，属必要）：

```text
$ grep -rn "isinstance(value, bool)" backend/services
field_types.py:27   （_to_int 入参）
field_types.py:89   （_to_bool 入参）
field_types.py:196  （serialize_value：只处理真正的 bool，不再猜测 int）
```

---

## EV-9 文档改名与审计（P10-004）

```text
[6.1_edit_rename_doc]      {"status":200, "title":"编辑者新标题"}
[6.2_edit_rename_category] {"status":403, "body":{"error":"没有执行该操作的权限"}}
[6.3_edit_rename_table]    {"status":403, "body":{"error":"没有执行该操作的权限"}}
[6.4_rename_audit]         {"action":"document.update","detail":{"old_title":"说明"},"target_name":"编辑者新标题"}
[6.5_edit_rename_duplicate]{"status":200}                 # 同级同名文档可并存
[6.6_edit_rename_blank]    {"status":400, "body":{"error":"名称不能为空"}}
```

- `old_title` 正确（记录的是改名前的名字）。
- 6.5 说明文档改名不受同级重名限制：`backend/services/nodes.py:_check_name_conflict` 只处理 `NODE_CATEGORY` 与 `NODE_TABLE`。

审计动作名核对（`probe3.py`，服务层直调不产生 `access_request.review`，属预期）：

```text
[v3.7_audit_access_request.review] {"count":0}      # 路由层才写，服务层直调不写
[v3.7_audit_node.acl.grant]        {"count":1,"detail":[{"permission":"view","principal_id":2,
                                    "principal_type":"user","request_id":1,"source":"access_request"}]}
```

---

## EV-10 授权主体接口（P10-008、P11-012）

```text
[7.1_principals_manage] {"status":200, "user_count":7,
  "user_names":["admin","mgr","ed","ro","nobody","pending","disabled"],
  "has_email":false, "includes_self":true, "has_pagination":false, "group_count":0}
[7.2_principals_view]   {"status":403, "body":{"error":"没有执行该操作的权限"}}
[7.3_principals_none]   {"status":403, "body":{"error":"没有访问该节点的权限"}}
[7.4_principals_confidential_mgr] {"status":404, "body":{"error":"节点不存在"}}
[7.5_grant_to_pending_user]       {"status":201, "body":{"message":"授权成功"}}
```

- P10-008 已解决（manage 可列主体并授权），`view/none` 稳定 403，保密节点 404。
- 但返回包含 `admin` / `pending` / `disabled` / 自己，无分页、可给 pending 用户授权 → P11-012。
- 代码：`backend/services/acl_view.py:grant_principals`（`assert_node_visible(user,node,'manage')` 后 `User.query.order_by(User.id).all()`）。

---

## EV-11 审批授权审计（P10-013）

```text
[8.1_approve_acl_audit] {"total_grant_logs":2,
  "for_node":[{"action":"node.acl.grant","target_id":1,
    "detail":{"permission":"view","principal_id":5,"principal_type":"user","request_id":1,"source":"access_request"}},
   {"action":"node.acl.grant","target_id":1,
    "detail":{"permission":"view","principal_id":6,"principal_type":"user"}}]}   # 手工授权那条无 source
```

代码：`backend/services/access_requests.py:168-190`（`record_audit('node.acl.grant', detail={... 'source': 'access_request', 'request_id': ...})`）；路由层 `backend/routes/access_requests.py:review` 仍写 `access_request.review`。

---

## EV-12 E2E 两轮与库计数（P10-018、P10-019、P11-008）

执行（pwsh，显式固定 E2E 库名）：

```powershell
$env:DS_ADMIN_PASSWORD=***; $env:E2E_SYSTEM_DB="ds_system_e2e"; $env:E2E_DATA_DB="ds_data_e2e"
npx playwright test   # 第 1 轮
npx playwright test   # 第 2 轮
```

```text
第 1 轮：16 passed (27.0s)
第 2 轮：16 passed (27.5s)
```

审批用例（`smoke.spec.js:351`）确实断言内容而非仅状态码：

```js
expect(created.status()).toBe(201)
…
const visible = await request.get(`/api/nodes/${nodeId}`, { headers: applicant.headers })
expect(visible.status()).toBe(200)
expect((await visible.json()).node.permission).toBe('view')
```

库计数（`e2e_residue.py`，只读）：

```text
轮次前：ds_system     {'users_like_e2e':0,'users_like_e2euser':0,'groups_like_E2E':0,'nodes_like_E2E':0,'users_total':5,'nodes_total':10}
轮次后：ds_system     {'users_like_e2e':0,'users_like_e2euser':0,'groups_like_E2E':0,'nodes_like_E2E':0,'users_total':5,'nodes_total':10}
轮次后：ds_system_e2e {'users_like_e2e':1,'users_like_e2euser':0,'groups_like_E2E':0,'nodes_like_E2E':0,'users_total':2,'nodes_total':0}
```

- 业务库零污染（P10-019 达成）。
- E2E 库残留 1 个 `e2e%` 用户（即 `smoke.spec.js:312` 的 `e2edisabled*`，前缀 `e2euser` 匹配不到）；因 `run_e2e_server` 每轮重建库，不跨轮累积 → P11-008。
- `smoke.spec.js:161-170` 的 `afterAll` 只 `execFileSync` 清理脚本，**无残留断言**（计划要求“断言业务库无 E2E 残留”未实现）。

---

## EV-13 权限矩阵复跑与抽查（P11-006、P11-013）

复跑（输出到仓库外，避免覆盖已提交文档）：

```powershell
.\.venv\Scripts\python.exe -m backend.scripts.permission_matrix_probe --output %TEMP%\ds_p11rev\matrix.md
# 已写入 ...
$ diff <(tail -n +6 %TEMP%\ds_p11rev\matrix.md) <(tail -n +6 docs/superpowers/reviews/2026-12-05-phase11-permission-matrix.md)
# 无差异（除第 5 行“生成时间”）
```

→ 矩阵**可复现**，数值稳定。

独立手工抽查 10 个格子（`spot.py`，自建资源、单独请求、不打探针）：

```text
tables.get/none 期望403           -> 403 "没有访问该节点的权限"
rows.create/ro 期望403            -> 403 "没有执行该操作的权限"
rows.create/ed 期望201            -> 201
tables.create/ro 期望403          -> 403 "没有在该分类下建表的权限"
nodes.get.hidden/mgr 期望404      -> 404 "节点不存在"
doc.download/ro 期望200           -> 200
nodes.acl.explain/none 期望403    -> 403 "没有访问该节点的权限"   # O-001 已顺带修复
nodes.acl.explain/ro 期望200      -> 200 {"effective":"view","source_node_id":1,...}
notifications.read/admin 期望404  -> 404 "通知不存在"
admin.access.review/ed 期望403    -> 404 "申请不存在"             # 先判存在后判权限 → P11-013
```

矩阵中**不能作为权限结论**的格子（代码可确定，非推断）：

| 矩阵行 | 值 | 原因（文件:行） |
| --- | --- | --- |
| `admin.users.put` | admin 404 | `backend/scripts/permission_matrix_probe.py:441` `self_id=context['user_ids'].get(role, 0)`；`:420` 的 `user_ids` 不含 `admin` → 请求 `/api/admin/users/0` |
| `admin.access.review` | 非 admin 全 409 | `:466` 按 `ROLES` 顺序执行，admin 先批准，后续拿到“已处理”409 |
| `recycle.restore` / `recycle.purge` | 非 admin 全 404 | 同上，批次已被 admin 恢复/彻底删除 |
| `tables.import` | 全员 400 | `:116-119` 上传 `b'not-a-real-xlsx'`，解析先于鉴权失败 |
| `rows.import` | ed/mgr 400、ro 403 | 400 表示“鉴权通过、解析失败”，矩阵未标注语义差异 |

接口数量核对：`/api/` 路由 × 方法（排除 HEAD/OPTIONS、排除 `api_not_found`）= **64**；矩阵“接口数 67”是探针行数（3 组同路由不同数据的行）。

---

## EV-14 断言强度与路由覆盖扫描

`assert_scan.py`（AST，`tests/test_*.py`）：

```text
total_tests= 301
status_only_count= 2
  STATUS_ONLY tests/test_access_requests.py#test_manager_can_review_own_subtree   # 断言的是业务字段 status=='approved'
  STATUS_ONLY tests/test_tables_api.py#test_non_admin_cannot_create_root_table    # 真·只断言状态码
no_assert_count= 0
```

区间断言（`grep "status_code in ("`）：

```text
tests/test_confidential_visibility.py:215  assert restore.status_code in (403, 404)
tests/test_tables_api.py:301               assert response.status_code in (403, 400)
```

- `test_non_admin_cannot_create_root_table` 实际返回 400（`routes/tables.py:84` 先判 `parent_id is None`），**鉴权分支未执行**。
- `test_confidential_ancestor_hides_recycle_batch` 的 `(403,404)` 正好掩盖 P11-005（实测 403）。
→ P11-010。

路由覆盖扫描（`cov.py`，64 个路由 × 方法逐一比对 `tests/` 文本）：

```text
api_methods= 64  no_test_reference= 5
  MISS POST /api/auth/logout                                  auth.logout
  MISS GET  /api/access-requests/mine                         access_requests.my_requests
  MISS GET  /api/admin/access-requests                        access_requests.pending_requests
  MISS POST /api/admin/access-requests/<int:request_id>/review access_requests.review
  MISS POST /api/notifications/read-all                       notifications.read_all
```

人工二次确认（`grep -rn "auth/logout\|access-requests/mine\|admin/access-requests\|read-all\|/review" tests/` 均为空）→ P11-009。

---

## EV-15 E2E 工具对业务库无保护（P11-002）

```text
backend/scripts/run_e2e_server.py:20  E2E_SYSTEM_DB = os.getenv('E2E_SYSTEM_DB', 'ds_system_e2e')
backend/scripts/run_e2e_server.py:21  E2E_DATA_DB = os.getenv('E2E_DATA_DB', 'ds_data_e2e')
backend/scripts/run_e2e_server.py:41-44
    def reset_databases():
        ensure_database(_database_config(E2E_SYSTEM_DB), reset=True)
        ensure_database(_database_config(E2E_DATA_DB), reset=True)
backend/scripts/init_db.py:35-36
        if reset:
            cursor.execute(f"DROP DATABASE IF EXISTS `{config['database']}`")
backend/scripts/e2e_cleanup.py:27-28  同上两个环境变量
backend/scripts/e2e_cleanup.py:116    nodes = Node.query.filter(Node.name.like('E2E%')).all()
backend/scripts/e2e_cleanup.py:85     def cleanup(prefix=DEFAULT_USER_PREFIX, group_prefix=DEFAULT_GROUP_PREFIX)
backend/scripts/e2e_cleanup.py:29     DEFAULT_USER_PREFIX = 'e2euser'
```

全仓检索“拒绝业务库”的保护：`grep -rn "ds_system\|ds_data" backend/scripts/e2e_cleanup.py backend/scripts/run_e2e_server.py` 只命中两行默认值定义（`:27-28` / `:20-21`），**没有任何 `if name in ('ds_system','ds_data'): sys.exit` 形式的守卫**（`cleanup_legacy.py` 有显式 `--yes` 与备份前置，E2E 两脚本没有）。

最小复现（未执行破坏性步骤，仅静态+构造确认）：`E2E_SYSTEM_DB=ds_system` 时 `_database_config()` 返回 `dict(DB_CONFIG, database='ds_system')`，`ensure_database(..., reset=True)` 即 `DROP DATABASE IF EXISTS \`ds_system\``。

---

## EV-16 探针副作用：上传目录与业务库备份（P11-003、P11-004）

配置取值来源（import 时绑定，`app.config` 覆盖无效）：

```text
backend/services/attachments.py:8        from ..config import UPLOAD_FOLDER
backend/services/document_files.py:7     from ..config import UPLOAD_FOLDER
backend/services/backup.py:9             from ..config import DATASHARE_DB_CONFIG, DB_CONFIG, UPLOAD_FOLDER
backend/scripts/permission_matrix_probe.py:216   'UPLOAD_FOLDER': os.path.join(UPLOAD_FOLDER, 'p11probe')   # 该覆盖不生效
```

实测污染（`find backend/uploads -type f -newermt "2026-12-04 15:45"`）：

```text
56 个文件，例如
backend/uploads/attachments/1/1/2/<uuid>_probe-admin.txt
backend/uploads/attachments/1/1/5/<uuid>_ab.txt
backend/uploads/documents/1/<uuid>_中文说明.txt
backend/uploads/documents/2/<uuid>_probe-secret.txt
```

备份副作用（探针 `admin.backup.post` → `services/backup.create_backup()` → 业务库配置）：

```text
backups/ds_backup_20261204_155340.zip（407.8 KB）
  ├─ ds_system.sql      ← 业务库全量
  ├─ ds_data.sql
  └─ uploads/…（含历史 probe-*.txt）
```

清理：`find backend/uploads -type f -newermt "2026-12-04 15:45" -delete`（首轮 56 个 + 继承 view 探针追加 2 个，共 58 个）+ `rm backups/ds_backup_20261204_155340.zip`；清理后 `find backend/uploads -newermt "2026-12-04 15:45"` 计数 = 0，`git status --porcelain=v1` 仅剩本轮两份 review 文档，业务库计数未变（EV-12）。

---

## EV-17 前端用例缺失/空断言（P10-016/017、P10-023、P11-007）

```text
$ grep -rn "Escape" frontend/tests
tests/a11y.spec.js:36,57     （TopBar 菜单）
tests/dialogs.spec.js:41-48  （confirm 对话框）
# 无 CategoryView “更多”菜单 ESC 用例  → 计划/验收声称的用例不存在

$ grep -rn "新建\|isAdmin\|create-root" frontend/tests
（空）                        # SideTree 管理员“+ 新建”无断言

$ grep -rn "recycle__list" frontend/src
（空）                        # phase11.spec.js 断言的选择器在组件里不存在 → 恒真
```

`frontend/tests/phase11.spec.js` 相关用例原文：

```js
it('recycle bin keeps action buttons on one line class', async () => {
  const wrapper = mount(RecycleBinView)
  await flushPromises()
  expect(wrapper.find('.recycle__list').exists()).toBe(false)   // 与按钮换行无关
})

it('admin user row exposes status and role', async () => {
  …
  expect(row.text()).toContain('admin')
  expect(row.text()).toContain('管理员')          // jsdom 不算布局；窄屏 CSS 为 display:none
  expect(row.get('.user-row__actions').isVisible()).toBe(true)
})
```

CSS 与断言相反（P10-016 部分修复）：

```text
frontend/src/views/AdminUsersView.vue:283  @media (max-width: 767px) { .user-row { display:grid; … } }
frontend/src/views/AdminUsersView.vue:300  .user-row__main { display: contents; }
frontend/src/views/AdminUsersView.vue:317  .user-row__role { display: none; }      ← 角色被隐藏
```

P10-017 的代码修复确实存在（`frontend/src/views/RecycleBinView.vue:148-166` `white-space: nowrap`；`:172` `@media (max-width:767px)` 纵向排列），只是没有能发现回归的断言。

P10-023 的前端白名单与后端一致：

```text
frontend/src/views/TableDesigner.vue:127-133   text→textarea, int→decimal/text, decimal→text, bool→text, date→datetime
backend/services/tables.py:34 SAFE_TRANSITIONS {('text','textarea'), ('int','decimal'), ('date','datetime'),
                                                ('int','text'), ('decimal','text'), ('bool','text')}
```

“有损被拒”的前端用例缺失（`grep "lossy" frontend/tests` 为空）。

前端视图测试覆盖清单（`grep "^import .* from '../src" frontend/tests`）：

```text
被 import 的视图：AdminUsersView / CategoryView / DocumentView / RecycleBinView / TableDesigner
未出现：TableView、AppLayout、LoginView、RegisterView
```

---

## EV-18 文档与流程一致性

```text
$ git log -1 --format="%H %ad %s" v0.9-phase11
bdd27da73f606639687facc6a318aa7c4b769e87 Fri Dec 4 14:57:16 2026 +0800 test(ops): 阶段十一补权限矩阵证据与验收记录（pytest 314 passed）
$ git tag -l --format='%(refname:short) %(objecttype) %(objectname:short)' | tail -1
v0.9-phase11 tag 1c28960
$ git show --stat --oneline v0.9-phase11
 backend/scripts/permission_matrix_probe.py                  | 555 ++++
 …/2026-12-05-ds-system-phase11-review-fixes.md              |   4 +-
 …/reviews/2026-12-05-phase11-acceptance.md                  |  91 +++
 …/reviews/2026-12-05-phase11-permission-matrix.md           |  82 +++
 tests/test_permission_matrix_probe.py                       | 107 +++
```

- tag 指向 `bdd27da` = HEAD，包含全部收尾 → 无“tag 漏提交”问题。
- 验收文档「五、提交记录」把最后一项写成「待提交 验收证据、矩阵探针与覆盖测试」，而它们就在 `bdd27da` 内（P11-015）。
- 计划复选框：`grep -c "\- \[ \]" 2026-12-05-…-review-fixes.md` = **0**。
- 计划 Task8 引用的备份存在：`backups/ds_backup_20261204_122043.zip 241.1K`。
- 旧表清理（O-004）：`SHOW TABLES` on `ds_data` = `['t_4f2afe70','t_a2aa48f5','t_d5e8fa47']`，`t_089855fa` 已不存在。
- O-005 未处理：`frontend/src/store/auth.js:74`、`views/LoginView.vue:97`、`views/RegisterView.vue:97` 仍 `console.error`。
- O-001 已修复但未记录：矩阵 `nodes.acl.explain` `none/hidden = 403`，本轮实测 403（EV-13）。

---

## 复现指引（供后续复核者）

1. 基线：`git status --porcelain=v1` → 空；`.\.venv\Scripts\python.exe -m pytest -q` → 314 passed；`cd frontend; npx vitest run` → 37 passed。
2. 关键结论复现：
   - P11-001：跑 `inherit_confid.py` 的等价 HTTP 步骤（EV-3），或直接读 `backend/services/acl.py:218-223` + `backend/services/nodes.py:381-385` 的口径差异。
   - P11-002：读 `run_e2e_server.py:41-44` 与 `init_db.py:35-36`；**不要**真的把 `E2E_SYSTEM_DB` 指向业务库。
   - P11-005：`POST /api/recycle-bin/<存在的无权批次>/restore` → 403；`<随机ID>` → 404。
   - P11-006/P11-013：读 `permission_matrix_probe.py:441`、`:466`，并按 `ROLES` 顺序看矩阵行。
3. 探针一律用一次性库（`*_p11rev` / `*_p11probe`），结束 `DROP DATABASE`；跑矩阵探针前先把 `--output` 指到仓库外（否则会覆盖已提交的矩阵文档）。
4. 复核结束检查：`git status --porcelain=v1` 为空、业务库 `SELECT COUNT(*)` 与开始一致、`SHOW DATABASES` 无 `*_p11*` 残留。
