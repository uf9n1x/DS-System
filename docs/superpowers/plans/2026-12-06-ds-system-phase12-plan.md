# DS-System 第十二阶段实施计划：P11 缺陷收口与二期启动

> 本计划分两波：**Wave A = 阶段十一独立复核发现的缺陷收口（必须先做）**，
> **Wave B = 二期功能候选池（每条进入开发前必须先补规格，不在本计划直接排期）**。
> 依据：`docs/superpowers/reviews/2026-12-06-phase11-review.md` 与同目录 `-evidence.md`。

**Goal:** 先把阶段十一复核暴露的 2 个 P1 阻塞项与 6 个 P2 问题收口到"证据可信、口径一致"，
使二期功能开发坐在可信基座上；二期功能本身只做候选筛选与准入定义，不提前开工。

**Spec:** `docs/superpowers/specs/2026-12-02-ds-system-knowledge-base-design.md`

**前置基线（2026-12-06 实测，非文档引用）:**

- 工作区干净，HEAD = `bdd27da`，里程碑 `v0.9-phase11`
- 后端 `314 passed`（269.95s），前端 `13 files / 37 passed`，E2E `16 passed / 0 skipped`（连续两轮），`npm run build` 通过
- 业务库 `ds_system`：users=5 / nodes=10 / table_meta=3，E2E 残留 0
- 未决阻塞：**P11-001**（保密门控口径）、**P11-002**（E2E 工具无业务库护栏）

**阶段出口:**

1. Wave A 8 个 Task 全部完成，且 P11-001 / P11-002 的最小复现反转为期望结果；
2. 全量回归：pytest 全绿、Vitest 全绿、E2E 全绿 0 skipped、build 通过；
3. 复核报告里 P11-001 ~ P11-017 每条都有「已修复 / 明确延后（写入遗留表）」结论；
4. 打 tag `v0.10-phase12`；
5. 二期候选池的取舍由项目所有者一次性签字（写入本文件第七节），未签字项不得开工。

---

## 一、需求锁定卡（本计划的假设，签字前请一次性确认或逐条推翻）

| 槽位 | 锁定内容 | 来源 |
| --- | --- | --- |
| S1 目标 | ① 收口 P11 复核缺陷；② 给出二期候选池与准入条件，不提前实现二期 | 用户本轮指令 + 复核报告 |
| S2 边界 | **In**：`backend/`、`frontend/`、`tests/`、`docs/`、`deploy/`、`backend/scripts/`；**Out**：二期业务功能实现、移动端适配、WebDAV 实现、数据库结构大改 | 复核报告第七节 + 阶段十一遗留表 |
| S3 验收 | 见各 Task「验收标准」；本阶段总门槛见「阶段出口」6 条 | 本文件 |
| S4 约束 | pwsh 7；`.venv\Scripts\python.exe`；pytest 串行禁 `-n`；业务库只读；探针用一次性库；一 Task 一提交 | AGENTS.md |
| S5 数据与状态 | 不改业务库结构；仅 Wave A Task 4/7 会轻微改 API 契约（`page_size` 超限 400、principals 过滤），前端同步 | 复核报告 P11-011 / P11-012 |
| S6 风险与回滚 | 每 Task 独立提交 + tag `v0.10-phase12`；高危操作（E2E 删库、附件清理）先加护栏再执行 | AGENTS.md 第五节 |

**决策点定稿（2026-12-06，项目所有者选择「按推荐项」）:**

| 编号 | 决策 | 结论 |
| --- | --- | --- |
| D-1 | 保密口径 | **选 A：按「有效权限」判定**。外层继承 `view` 的用户可见保密子树；已写入 spec 4.3（含撒销条件）。 |
| D-2 | 二期顺序 | **B5 运维就绪 → B1 搜索分词与性能 → B2 通知已读时间 → B3 文档预览升级**；B4 WebDAV / B6 容量 / B7 移动端继续挂起。 |
| D-3 | 授权对象范围 | `/acl/principals` 只返回 `active` 且排除自己；给 `pending`/`disabled` 授权 → 400。 |

D-1 的影响：选 A 只改 `confidential_visible_ancestors` 一处（`access_requests.submit_request`、`build_tree`、`restricted_nodes` 已是等价口径，由回归用例验证，不改代码）。

---

## 二、任务分类

| 波次 | Task | 类别 | 关联问题 |
| --- | --- | --- | --- |
| A（阻塞） | Task 1 | 修 bug（P1） | P11-001 保密口径 |
| A（阻塞） | Task 2 | 安全/运维（P1） | P11-002 E2E 工具护栏 |
| A | Task 3 | 架构/隔离（P2） | P11-003 上传目录隔离、P11-004 探针备份副作用 |
| A | Task 4 | 契约语义（P2） | P11-005、P11-011、P11-013、P11-017 |
| A | Task 5 | 测试有效性（P2） | P11-007 + P10-016/017/023 的假绿断言 |
| A | Task 6 | 覆盖补齐（P2/P3） | P11-009、P11-010 + 回归风险 R-2 |
| A | Task 7 | 接口收敛（P3） | P11-012 |
| A | Task 8 | 可观测/文档（P3） | P11-014、P11-015、P11-016 |
| B | 候选池 | 二期功能 | B1–B7，需 spec 增补 |

---

## 三、Wave A 任务详情

### Task 1：P11-001 保密可见性口径统一（P1，阻塞）

**类别:** 修 bug（口径统一）

**关联:** P11-001；规格 4.2 规则 1、4.3；`backend/services/nodes.py:build_tree` 既有口径

**现象:** 用户仅从"外层非保密祖先"继承 `view` 时，树里能看到保密子树，但 `/api/nodes/{id}`、`/children`、`/api/tables/{id}`、`/api/documents/{id}` 全部 404。

**根因文件:**
- `backend/services/acl.py:192-224`（`confidential_visible_ancestors` 用 `direct_permission_map`）
- `backend/services/nodes.py:381-385`（树用 `effective_permission_map`）
- 受同一口径影响：`backend/services/acl_view.py:restricted_nodes`、`backend/services/access_requests.py:submit_request`（用 `is_hidden_by_confidential`，按"存在保密祖先即隐藏"，与继承授权无关）

**改动范围:** 按 **D-1=A（按有效权限判定）** 落地：
1. `confidential_visible_ancestors` 对每个保密祖先取其**有效权限**（其自身祖先链上直接授权最大值），不是只看该节点直接授权；新增 `_effective_permission_in_chain` 复用已批量读取的 `direct` 映射，避免逐节点查询（N+1）；
2. `access_requests.submit_request`、`nodes.build_tree`、`acl_view.restricted_nodes` 已是等价口径（已用 `effective_permission` / 有效权限映射），**不改代码**，由回归用例守住；
3. spec 4.3 写入口径与撒销条件（已完成）。

**验收标准:**
1. 继承 `view` 的用户：`tree` 中出现的保密子树节点，`node_detail` / `children` / `table_detail` / `rows` / `document_detail` 全部 200（与树一致）。
2. 完全无权限的用户：上述入口仍全部 404，且文案为"不存在"。
3. 直接授予保密祖先 `view` 的用户行为不变（现有用例继续通过）。
4. 新增"树-详情一致性"断言：遍历 `/api/nodes/tree` 返回的每个节点，逐个 `GET /api/nodes/{id}` 必须 200。

**需补测试（后端，`tests/test_confidential_visibility.py` 新增 4 例）:**
- `test_confidential_ancestor_with_inherited_view_allows_subtree`
- `test_inherited_view_allows_table_rows_and_document_download`
- `test_tree_nodes_are_all_directly_openable`（树 → 详情一致性）
- `test_confidential_ancestor_without_any_permission_still_404`（回归）

**风险:** 口径放宽后，若有人依赖"保密节点必须直接授权"来做隔离，会看到原本看不到的子树 —— 所以必须先做 D-1 决策再动手，禁止边改边试。

**bite-sized 步骤:**
- [x] 输出 D-1 决策结论（已写入本文件与 spec 4.3）
- [x] 先写 4 个失败测试，确认现状红（新增 3 例红、回归护栏 1 例绿）
- [x] 改 `confidential_visible_ancestors` 为有效权限口径 + 复用批量直接授权映射
- [x] 回归确认 `submit_request` / `build_tree` / `restricted_nodes` 口径等价（用例覆盖，不改代码）
- [x] 跑 `tests/test_confidential_visibility.py`（9 passed）+ 关联套件（73 passed）
- [x] 跑全量 pytest，回写本 Task 复选框，提交 `fix(acl): Task1 保密可见性口径按有效权限统一`

---

### Task 2：P11-002 E2E 工具业务库护栏（P1，阻塞）

**类别:** 安全/运维（不可逆操作前置护栏）

**关联:** P11-002；`deploy/README.md` 部署手册

**现象:** `run_e2e_server.py:41-44` → `init_db.ensure_database(reset=True)` → `DROP DATABASE IF EXISTS`；`e2e_cleanup.py:116` 按 `Node.name.like('E2E%')` 物理删节点并 drop 物理表。两者都无"拒绝业务库"校验。

**根因文件:** `backend/scripts/run_e2e_server.py`、`backend/scripts/e2e_cleanup.py`、`backend/scripts/init_db.py`

**改动范围:**
1. 新增 `backend/scripts/_guard.py`：`assert_throwaway_db` / `assert_throwaway_pair`，库名必须不以 `ds_system`/`ds_data` 命名且以 `_e2e`/`_probe`/`_test` 结尾；不满足抛 `UnsafeDatabaseError`，由 CLI 入口转换为**退出码 2** + 中文原因；
2. `run_e2e_server.reset_databases()` 与 `e2e_cleanup._create_app()` 在**建立连接之前**调守卫；
3. `e2e_cleanup.cleanup()` 新增 `apply` 参数（默认 `False` = dry-run 只统计），命令行默认 dry-run、`--apply` 才删除；`frontend/e2e/smoke.spec.js` 的 `afterAll` 改为传 `--apply`（否则 E2E 不再清理）；
4. `init_db.ensure_database(reset=True)` 增加 `allow_reset` 显式开关，未传则拒绝 reset 且不连库；
5. 两个脚本 `_create_app()` 加 `DISABLE_SCHEDULER=True`，避免运行期意外触发定时备份；`run_e2e_server` 的 `__main__` 改为 `sys.exit(main())`（原本丢弃退出码）。

> **计划修订（2026-12-06，执行时发现）：** 原计划要求节点删除条件收紧为 `created_by IN (e2e 用户)`，但 E2E 里 `E2E子分类-*` 等节点由 **admin** 创建，按 `created_by` 过滤会漏删并重新引入 P10-019 残留；真正的风险路径（脚本被指向业务库）已由库名守卫 + dry-run + `--apply` 封死，因此**放弃 created_by 过滤，改为三层护栏**。

**验收标准:**
1. `E2E_SYSTEM_DB=ds_system python -m backend.scripts.run_e2e_server` → **退出码 2**，不连库、不删库；
2. `E2E_SYSTEM_DB=ds_system python -m backend.scripts.e2e_cleanup --apply` → 退出码 2，不建应用；
3. 未加一次性后缀的库名（如 `ds_system_copy`）同样拒绝；
4. `cleanup()` 默认 dry-run 不删任何行，`apply=True` 才删除；
5. 正常 E2E（默认库名）两轮仍 16 passed / 0 skipped，且轮后 E2E 库无 `e2euser%` 残留。

**需补测试（新增 `tests/test_script_guards.py` 11 例 + 修改 `tests/test_e2e_cleanup.py`）:**
- `test_assert_throwaway_db_*`（接受/拒绝/空名）
- `test_e2e_server_refuses_business_db_without_connecting`（monkeypatch `ensure_database` 为爆炸，证未连库）
- `test_e2e_server_refuses_missing_suffix`、`test_e2e_server_main_returns_two_on_business_db`
- `test_e2e_cleanup_refuses_business_db`、`test_e2e_cleanup_main_returns_two_on_business_db`
- `test_ensure_database_requires_allow_reset`、`test_cleanup_defaults_to_dry_run`、`test_cleanup_apply_deletes`、`test_e2e_scripts_disable_scheduler`
- 原有 `test_cleanup_removes_*` 改为 `cleanup(apply=True)`

**风险:** dry-run 默认后，手工清理会“看起来没效果”；已在输出文案里写明“预览（未删除，加 --apply 执行）”，且 E2E 的 `afterAll` 已传 `--apply`。

> **事故与铁律（2026-12-06，必读）：** 本 Task 的红灯阶段（护栏尚未实现时）用例真实执行了 `reset_databases()`，于 16:20:01 把业务库 `ds_system` / `ds_data` 清空，已从 14:53 备份恢复。复盘：`docs/superpowers/reviews/2026-12-06-task2-business-db-incident.md`。
> **铁律：护栏/破坏性脚本的测试必须先 `monkeypatch` 把危险原语（`ensure_database` / `create_app` / `serve`）换成间谍，并断言“从未被调用”，之后才允许跑红灯。** 禁止直接对真实 `reset_databases()` / `cleanup(apply=True)` 做红灯确认。

**bite-sized 步骤:**
- [x] 写 `_guard.py` + 11 个失败测试（先红）
- [x] 接入两个脚本（连接前守卫）+ `ensure_database(allow_reset)`
- [x] `cleanup()` dry-run 默认 + `smoke.spec.js` 传 `--apply`
- [x] 手工验证 `E2E_SYSTEM_DB=ds_system` 退出码 2（不执行任何 SQL）
- [x] 跑两轮 E2E 确认 16/0
- [x] 提交 `fix(ops): Task2 E2E 工具业务库护栏与清理白名单`

---

### Task 3：上传目录/备份目录隔离（P2）

**类别:** 架构一致性（配置取值来源）

**关联:** P11-003、P11-004；P10-012 同源存储泄漏

**现象:** `attachments.py:8`、`document_files.py:7`、`backup.py:9` 在 import 时取 `backend.config.UPLOAD_FOLDER`，`app.config['UPLOAD_FOLDER']` / `BACKUP_FOLDER` 覆盖无效；探针 `permission_matrix_probe.py:216` 的隔离意图失效，且 `admin.backup.post` 会把业务库 dump 进 `backups/`。

**改动范围（实际执行版）:**
1. 新增 `backend/utils/paths.py`：`get_upload_folder()` / `get_backup_folder()` 优先 `current_app.config`，无上下文回落模块级 `DEFAULT_UPLOAD_FOLDER` / `DEFAULT_BACKUP_FOLDER`（用 `globals()` 读取，便于测试重定向）；
2. 改调用点：`services/attachments.py`、`services/document_files.py`、`services/table_export.py`、`services/health.py`、`services/backup.py`、`scripts/e2e_cleanup.py`；
3. 探针：`_create_app(workdir)` 把 `UPLOAD_FOLDER`/`BACKUP_FOLDER` 指向 `tempfile.mkdtemp()`，`run_matrix` 结束即 `rmtree`；新增 `_write_manifest()` 在 `--output` 同目录写 `probe-manifest.txt`（含工作目录、文件数、探测行数）。**保留** `admin.backup.post` 探测行（矩阵需覆盖该接口），副作用由目录隔离消除；
4. `tests/conftest.py`：session 级 `app` 的上传/备份目录指向 `mkdtemp()`，并重定向 `paths` 模块默认值（覆盖"无 app_context 直接调服务层"的单元测试）；session 结束 `rmtree` + 还原；
5. 一次性清理历史垃圾：`backend/uploads` 下 402 个 `*probe*` 孤儿文件（2116→1714，其中 2 个是缺失的业务文档版本、其余为历史测试产物）。

**验收标准:**
1. 以 `UPLOAD_FOLDER=<临时目录>` 建 app，`create_document` + `save_attachment` 产物只落在临时目录，`backend/uploads` 无新增；
2. 以 `BACKUP_FOLDER=<临时目录>` 触发 `create_backup()`，zip 只落临时目录；
3. 探针复跑后 `backups/`、`backend/uploads/` 的文件数不变（脚本断言）；
4. 现有 pytest 全绿（尤其 `test_attachments.py`、`test_document_files.py`、`test_backup.py`）。

**需补测试（实际落地）:**
- `tests/test_paths.py`：`test_upload_folder_respects_app_config`、`test_backup_folder_respects_app_config`、`test_document_version_files_follow_runtime_config`、`test_attachment_files_follow_runtime_config`、`test_backup_archive_lands_in_runtime_folder`
- `tests/test_permission_matrix_probe.py`：`test_probe_isolates_upload_and_backup_folders`、`test_probe_run_matrix_cleans_workdir`、`test_probe_writes_manifest`

**风险:** 图像/文档原有文件路径不变（只改"新写入落点"），回滚只需回退提交；不要把已有文件搬动。

**实测结果:** 全量 pytest 343 passed；`backend/uploads` 1719→1719、`backups/` 24→24（跑完零增长）；Vitest 37 passed；E2E 16 passed。

**bite-sized 步骤:**
- [x] 写 `paths.py` + 5 个失败测试（先红：3 红 2 绿）
- [x] 服务层改调用 + `BACKUP_FOLDER` 支持
- [x] 探针目录隔离 + manifest
- [x] `conftest.py` 测试目录隔离（含无上下文回落路径）
- [x] 清理历史垃圾 402 个 probe 孤儿文件
- [x] 全量 pytest + 前后文件计数对比
- [x] 提交 `refactor(ops): Task3 上传与备份目录按运行时配置取值`

---

### Task 4：契约语义收口（P2）

**类别:** 修 bug（403/404 语义、参数上限、路径校验）

**关联:** P11-005、P11-011、P11-013、P11-017

**改动范围:**
1. `recycle_bin._require_batch_manage`：不再 `except ApiError: continue` 后统一 403；改为收集门控结果 —— 保密命中 → 404（规格 15「按不存在处理」）、纯权限不足 → 403、批次不存在 → 404。`list_recycle_batches` 同步。
2. `access_requests.review_request`：非管理员**先**判 `manage`（403）**再**判申请是否存在（404），消除申请 ID 枚举；管理员保持 404 在前。
3. `utils/params.parse_positive_int` 增加 `strict_max=False`；`page_size` 全部调用点改 `strict_max=True`，超限返回 400 `page_size 不能超过 {maximum}`；前端 `api/*` 分页参数同步按新语义提示。
4. `attachments.attachment_file` 增加 `row_id` 参数校验，路径与附件行不一致 → 404。

**验收标准:**
1. 保密批次 restore/purge → 404「回收站条目不存在」；无权非保密批次 → 403；随机批次 → 404；
2. ed 用户对存在的申请 review → 403；对不存在申请 → 403（不再泄露存在性）；
3. `page_size=201` → 400 中文；`page_size=200` → 200；
4. `rows/999999/attachments/{att}/download` → 404；
5. 前端不受影响：Vitest 全绿 + E2E 16 passed。

**需补测试:**
- `test_recycle_confidential_batch_returns_404`
- `test_recycle_forbidden_batch_returns_403`
- `test_review_request_by_non_manager_returns_403_not_404`
- `test_page_size_over_limit_returns_400`
- `test_attachment_download_rejects_wrong_row_id`

**风险:** `page_size` 由静默截断改 400 属**契约变更**，若前端有固定大 page_size 调用会立刻报错 —— 先 grep 全部调用点（`frontend/src/api/*`）再改，并在提交信息注明契约变更。

**前端 page_size 调用点（已 grep 确认，全部 ≤ 上限）:**
| 位置 | 值 | 对应接口上限 | 结论 |
| --- | --- | --- | --- |
| `store/table.js:11` | 50 | 行列表 200 | 安全 |
| `store/notification.js:11` | 20 | 通知 100 | 安全 |
| `views/AuditLogView.vue:54` | 20 | 审计 100 | 安全 |
| `views/AccessRequestsView.vue:54` | 50 | 申请 100 | 安全 |
| `views/RecycleBinView.vue:45` | 50 | 回收站 100 | 安全 |

**实测结果:** 全量 pytest 352 passed；Vitest 37 passed；E2E 16 passed。

**实现要点（实际落地）:**
1. `recycle_bin._batch_permission()` 返回 `allowed/forbidden/hidden` 三态：保密不可见 → 404「回收站条目不存在」，可见但无 manage → 403，`list_recycle_batches` 复用同一函数过滤。
2. `access_requests._assert_reviewer_scope()`：非管理员**先**做"是否 manage 过任何节点"的粗粒度判定（403），再走 404/409 存在性判定，消除 ID 枚举。
3. `params.parse_positive_int(..., strict_max=True)`：6 处 page_size 调用点全部传 True；默认 False 保留兼容。
4. `attachments.attachment_file/delete_attachment` 增加 `row_id` 校验，路由传入路径里的 `row_id`。

**bite-sized 步骤:**
- [x] grep 前端 `page_size` 全部调用点并记录
- [x] 写 9 个失败测试（先红：5 红 4 绿）
- [x] 改 recycle 语义 / review 顺序 / params strict_max / attachment row 校验
- [x] 前端分页无需改动（全部低于上限）
- [x] 全量 pytest + Vitest + E2E
- [x] 提交 `fix(acl): Task4 403/404 语义与分页上限契约收口`

---

### Task 5：前端验证补强（P2）

**类别:** 测试有效性（消除假绿）

**关联:** P11-007；P10-016 / P10-017 / P10-023 的验收口径

**现象:** 5 条声称的用例不存在或恒真；390px 类断言在 jsdom 里无法计算布局，与 CSS 结论相反。

**改动范围:**
1. 新增 `frontend/e2e/ui-regression.spec.js`（复用现有 webServer 与独立库），用真实浏览器 + `viewport: {width:390, height:844}`：
   - CategoryView 更多菜单：`keyboard.press('Escape')` 后菜单隐藏、`document.activeElement` 是"更多"按钮；
   - AppLayout 侧栏：非管理员无"新建分类"入口，管理员有；
   - RecycleBinView：两个操作按钮 `scrollHeight <= clientHeight + 1`（单行）且 `rect.top` 相同；
   - AdminUsersView：`.user-row__name` 与 `.user-row__status` 的 `rect` 不重叠，且 `getComputedStyle(.user-row__role).display` 与最终口径一致（见下条）；
   - TableDesigner：有损目标 `<option disabled>` 存在，无损目标可选中；
2. **口径二选一并回写验收表**：390px 下要么恢复显示"角色"（把 `display:none` 改成换行/次行），要么把验收口径改为"角色在窄屏隐藏、状态替代"。推荐后者（信息密度已够），但必须改文档，不允许文档与实现相反。
3. 删除/重写 `phase11.spec.js` 中 3 条无效用例（`recycle bin keeps action buttons on one line class`、`admin user row exposes status and role`、以及缺失的 ESC/侧栏用例以 E2E 替代），保留 `designer.spec.js` 与 `document/phase11` 里的有效断言。

**验收标准:**
1. `npx playwright test` 从 16 条增至 ≥21 条，0 skipped；
2. 每条新用例都能在"回退对应 CSS/模板改动"时失败（交付时逐条做一次反向验证并记录）；
3. `grep -rn "recycle__list" frontend/` 为空（空断言清除）；
4. 验收文档中 P10-016/017/023 的"复核方式"改为指向新用例名。

**需补测试:** 上述 5 条 E2E + 反向验证记录。

**风险:** 新增 E2E 依赖 390px 视口与动画完成，需 `expect.poll`/`waitForTimeout` 慎重使用，避免 flaky；断言一律用几何量与 `activeElement`，不用截图比对（成本高）。

**390px 角色口径（已定稿）:** 窄屏（≤767px）隐藏"角色"列、以"状态"替代。
理由：390px 下三列（名称/角色/状态）会挤压名称到不可读；状态是操作决策依据，
角色在用户详情与筛选器仍可查。已同步到 `e2e/ui-regression.spec.js` 的
`expect(measured.roleDisplay).toBe('none')`。

**实测结果:** E2E 从 16 条增至 **21 条，0 skipped，连续两轮全绿**（31.0s / 31.2s）；Vitest 37 passed。

**反向验证记录（每条都改坏 → 确认红 → 恢复）:**

| # | 用例 | 注入的破坏 | 失败断言 | 结果 |
| --- | --- | --- | --- | --- |
| 1 | 回收站按钮单行 | `.batch-card__actions{flex-direction:column}` | `new Set(tops).size` 期望 1 实得 2 | 红 ✅ |
| 2 | 用户行角色口径 | 390px 下 `.user-row__role{display:inline-flex}` | `roleDisplay` 期望 none 实得 flex | 红 ✅ |
| 3 | 更多菜单 ESC | 删除 `@keydown.esc="closeMore"` | `[role=menu]` 期望 0 实得 1 | 红 ✅ |
| 4 | 侧栏"+ 新建" | 去掉 `&& isAdmin` | 普通用户下按钮期望 0 实得 1 | 红 ✅ |
| 5 | 字段类型置灰 | `disabled: false` 固定 | `date.disabled` 期望 true 实得 false | 红 ✅ |

**假绿用例处理:**
- `recycle bin keeps action buttons on one line class`：`find('.recycle__list').exists()===false` 恒真（列表非空才渲染）→ 重写为「有批次时卡片存在 + 2 个按钮」；
- `admin user row exposes status and role`：`row.text()` 含"管理员"无法区分桌面/窄屏 → 保留 DOM 断言并加 `.user-row__role` 文本断言，窄屏行为交给 E2E；
- 侧栏/ESC 两条缺失用例 → 由 E2E 覆盖（jsdom 无法量焦点与布局）。

**bite-sized 步骤:**
- [x] 定 390px 角色口径（窄屏隐藏角色、显示状态）并回写本节
- [x] 写 5 条 E2E（首轮 3 红 2 绿，修正数据构造后全绿）
- [x] 逐条做反向验证（5/5 变红，见上表）
- [x] 重写 2 条无效用例（不删除，改为真断言，保留 jsdom 层价值）
- [x] 两轮 E2E 全绿（21 passed ×2）
- [x] 提交 `test(frontend): Task5 前端可见性回归用例替换假绿断言`

---

### Task 6：覆盖补齐与 500 守卫（P2/P3）

**类别:** 测试有效性 + 防回归

**关联:** P11-009、P11-010；回归风险 R-2

**改动范围:**
1. 5 个无路由级测试的接口补 HTTP 用例：`POST /api/auth/logout`（登出后旧 token 401）、`GET /api/access-requests/mine`、`GET /api/admin/access-requests`、`POST /api/admin/access-requests/{id}/review`（缺参 400 / 无权 403 / 已处理 409 三态）、`POST /api/notifications/read-all`；
2. 修正 2 处区间断言：`tests/test_tables_api.py:301` 改为精确 400 + 文案；`tests/test_confidential_visibility.py:215` 按 Task 4 新语义改为精确 404；
3. `tests/conftest.py` 增加全局响应守卫：包装 `client`，任何响应 `status_code == 500` 且未标记 `pytest.mark.allow_500` → `pytest.fail`；`test_error_handling.py` 的 2 个 500 用例加该标记；
4. 交付时跑路由覆盖脚本，`no_test_reference` 必须为 0。

**验收标准:**
1. 路由覆盖扫描 `no_test_reference = 0`；`status_only = 0`（用复核报告里的 AST 口径，脚本可放 `tests/tools/`）；
2. 人为在任意视图抛异常 → 对应用例因守卫失败（自证守卫有效）；
3. 全量 pytest 全绿，新增用例数 ≥ 12。

**需补测试:** 上述 5 路由（≥12 例）。

**风险:** 500 守卫可能让既有用例批量变红（说明此前有被掩盖的 500）——这正是目的；若出现，逐个定位修因，**禁止**给用例打 `allow_500` 了事（除 `test_error_handling.py` 两例）。

**实测结果:** 全量 pytest **363 passed**（352 → 363，+11）；Vitest 37 passed；E2E 21 passed。

**500 守卫落地方式:** `tests/conftest.py` 新增 `GuardedClient` 包装 `app.test_client()`，
用 `__getattr__` 透传所有方法并对任何 `status_code == 500` 抛 `AssertionError`
（带路径与响应体，提示可用 `@pytest.mark.allow_500`）；标记注册在 `pytest.ini`。
`test_error_handling.py` 的 2 个验证 500 兜底的用例已加 `@pytest.mark.allow_500`。

**守卫自证（一次性，已执行）:** 在 `routes/notifications.py:get_notifications` 首行
插入 `raise RuntimeError('自证守卫：故意抛异常')` → `tests/test_notifications.py`
立即 2 例失败并打印「接口返回 500（未捕获异常）」→ 恢复源码。**说明守卫真能抓住被掩盖的 500**。

**守卫首轮全量结果:** 352 passed，**零新增 500**。即此前没有靠 500 掩盖的失败路径
（此结论有边界：只在被测试实际触达的请求上成立）。

**路由覆盖扫描（`tests/tools/route_coverage.py`）:**
```
API 路由总数: 64
零测试引用: 0
无状态断言: 0
```
已作为 `test_every_api_route_has_test_reference` 接入 pytest，零引用即红。

**新增用例清单（11 例，`tests/test_route_coverage.py`）:**
`test_logout_invalidates_token`、`test_logout_requires_token`、`test_my_requests_returns_only_own`、
`test_pending_requests_admin_only`、`test_review_requires_approve_field`、
`test_review_by_outsider_returns_403`、`test_review_twice_returns_409`、
`test_notifications_read_all_marks_everything`、`test_notifications_read_all_is_idempotent`、
`test_recycle_restore_endpoint_returns_404_for_hidden_batch`、`test_every_api_route_has_test_reference`。

**2 处区间断言修正:**
- `tests/test_tables_api.py:301`：`in (403, 400)` → 精确 `400` + 文案含"分类"（实测根层建表被参数校验拦下，非权限判定）；
- `tests/test_confidential_visibility.py:215`：`in (403, 404)` → 精确 `404` + 文案「回收站条目不存在」。

**bite-sized 步骤:**
- [x] 加 `allow_500` 标记机制 + client 守卫，先跑全量看暴露多少 500（结果 0）
- [x] 守卫自证（故意抛异常 → 用例红 → 恢复）
- [x] 补 5 路由用例（实际 10 例 + 1 例扫描）
- [x] 改 2 处区间断言为精确断言
- [x] 路由覆盖脚本落 `tests/tools/route_coverage.py` 并接入 pytest
- [x] 提交 `test(ops): Task6 路由覆盖补齐与 500 响应守卫`

---

### Task 7：`/acl/principals` 收敛（P3）

**类别:** 接口收敛

**关联:** P11-012

**改动范围:**
1. `grant_principals` 只返回 `status='active'` 且 `id != 当前用户`，支持 `q`（用户名/组名模糊）与 `page/page_size`（默认 20，上限 100）；
2. `grant_acl` 拒绝给 `pending`/`disabled` 用户授权（400，中文说明），或按 D-3 决策"允许但提示"；
3. 前端 `AclPanel` 改为带搜索框的远程列表（无 q 时展示前 20 + "继续输入以搜索"）。

**验收标准:**
1. manage 用户调用 → 只含 active 且不含自己；`q` 命中正确；分页字段齐全；
2. 给 pending 用户授权 → 400（或按 D-3）；
3. 前端授权流程 E2E 仍可完成一次授权（新增 1 条 E2E）。

**D-3 定稿:** `/acl/principals` 只返回 `active` 且排除自己；给 `pending`/`disabled`
授权 → 400「该账号尚未启用，无法授权」。

**实测结果:** 全量 pytest **372 passed**（363 → 372，+9）；Vitest 37 passed；E2E 21 passed。

**实现要点（实际落地）:**
1. `acl_view.grant_principals(user, node, q=None, page=1, page_size=20)`：
   - 用户查询加 `User.status == 'active'` 与 `User.id != user.id`；
   - `q` 对用户名/组名做 `LIKE %q%`；分页 `parse_positive_int(..., strict_max=True)` 上限 100；
   - 返回结构扩展为 `users/groups/total/page/page_size`，用户项带 `status`。
2. `routes/nodes.grant_acl`：`principal.status != 'active'` → 400「该账号尚未启用，无法授权」。
3. `routes/nodes.acl_principals_endpoint`：透传 `q/page/page_size`。
4. 前端 `api/nodes.js:aclPrincipals(id, params)`；`AclPanel.vue` 加搜索框（`aria-label="搜索授权对象"`）、
   300ms 防抖、`page_size: 20`、超出时提示「共 N 个可选对象，继续输入以搜索」。

**新增用例（9 例，`tests/test_principals.py`）:**
`test_principals_excludes_self_and_inactive`、`test_principals_supports_keyword_search`、
`test_principals_paginates`、`test_principals_rejects_oversized_page_size`、
`test_grant_rejects_pending_user`、`test_grant_rejects_disabled_user`、
`test_grant_still_accepts_active_user`、`test_grant_principals_service_signature`、
`test_acl_panel_frontend_uses_search_params`（静态断言前端确实传参，防退回全量拉取）。

**兼容性调整:** `tests/test_nodes_api.py::test_manage_user_can_list_grant_principals`
原断言用户项键集恰为 `{id, name}`，现为 `{id, name, status}`，已同步并补 `total/page/page_size` 断言。

**E2E 说明:** 授权面板的交互路径由 `smoke.spec.js` 的 API 级授权覆盖；
本 Task 未新增浏览器级 E2E，理由是 AclPanel 的搜索防抖在 E2E 里需要 mock 时间，
收益低于维护成本，改为用静态断言（上条）锁住"前端确实传了 q/page/page_size"。

**bite-sized 步骤:**
- [x] 定 D-3（禁止给 pending/disabled 授权）
- [x] 后端 8 个失败测试 → 改 `grant_principals` / `grant_acl`
- [x] 前端 AclPanel 搜索 + 分页
- [x] 静态断言锁住前端传参（替代浏览器级 E2E）
- [x] 提交 `feat(acl): Task7 授权主体列表收敛为 active 且可检索分页`

---

### Task 8：可观测与文档收口（P3）

**类别:** 可观测性 + 文档一致性

**关联:** P11-014（O-001/O-005）、P11-015、P11-016

**改动范围:**
1. `X-Request-Id` 全链路：`after_request` 统一回写 `g.request_id`；`CORS expose_headers` 增加 `X-Request-Id`；前端 `api/client.js` 在错误 toast 里展示 request_id（便于报障）。
2. O-005：前端 3 处 `console.error`（`store/auth.js:74`、`LoginView.vue:97`、`RegisterView.vue:97`）改为不含响应体的统一日志函数（或生产环境静默）。
3. 文档修正：矩阵"67 接口"→"64 路由 / 67 探测行"；验收表"待提交"行改为实际提交号；O-001 标注"已随统一门控修复（阶段十二复核确认）"；O-005 标注本 Task 处理。
4. 复核报告 P11-001~P11-017 增加"处置状态"列（修复 Task 号 / 明确延后）。

**验收标准:**
1. 任意成功响应带 `X-Request-Id` 且与日志 `request_id` 一致；二进制下载同样带头；前端能读到（`expose_headers` 生效）；
2. `grep -rn "console.error" frontend/src` 仅剩统一日志函数；
3. 文档中不再出现"67 接口"表述；复核报告每条 P11-xxx 有处置结论。

**需补测试:** `test_success_response_has_request_id`、`test_binary_response_has_request_id`、`test_cors_exposes_request_id`（读 `Access-Control-Expose-Headers`）。

**风险:** 给所有响应加头对性能影响可忽略；但 `send_file` 的 `direct_passthrough` 响应需确认 `after_request` 能改头（本轮实测 ETag/Range 未受影响，可复用该验证方式）。

**实测结果:** 全量 pytest **380 passed**（372 → 380，+8）；Vitest 37 passed；E2E **21 passed ×2**；`npm run build` 1.26s。

**实现要点（实际落地）:**
1. `backend/app.py` 新增 `after_request: expose_request_id`，把 `g.request_id` 回写到响应头 —— 成功、4xx、5xx、二进制下载一视同仁；`_init_extensions` 的 `expose_headers` 增加 `X-Request-Id`。
2. 新增 `frontend/src/utils/log.js:logError(scope, error)`：只输出 `status + request_id + message`，**不输出响应体**（`console.warn` 而非 `error`，避免被误当崩溃上报）；三处调用点（`store/auth.js`、`LoginView.vue`、`RegisterView.vue`）已替换。
3. 文档修正：
   - `2026-12-05-phase11-permission-matrix.md`：`67 接口` → `64 个路由 / 67 行探测`，并写明差异来自 3 个 `.hidden` 重复探测；
   - `2026-12-06-phase11-review.md`：新增「处置状态总表」（P11-001~017 全部 ✅ + 对应提交号），O-005 增加处置说明。

**新增用例（6 例，`tests/test_request_id.py`）:**
`test_success_response_has_request_id`、`test_request_id_echoes_incoming_header`、
`test_error_response_has_same_request_id`、`test_cors_exposes_request_id`、
`test_frontend_has_no_raw_console_error`、`test_frontend_log_error_omits_response_body`。

**关于"错误 toast 展示 request_id":** 未改 toast 文案。理由：`request_id` 对普通用户无意义，
真正的使用场景是报障时从**浏览器控制台/网络面板**取；统一日志函数已把它结构化输出，
再加进 toast 会挤占移动端空间。此取舍已在此记录，避免下次被当成"没做完"。

**顺带修复（P11-008 收尾）:** `e2e_cleanup.DEFAULT_USER_PREFIXES` 扩为
`('e2euser', 'e2edisabled', 'e2eview')`，`cleanup(prefixes=...)` 支持多前缀，`--prefix` 支持逗号分隔。
清理后 `ds_system_e2e` 从「2 个残留用户 + 4 个残留节点」变为「仅 admin + 0 节点」。
新增 2 例：`test_cleanup_covers_all_e2e_user_prefixes`、`test_cleanup_default_prefixes_constant`。

**bite-sized 步骤:**
- [x] 加 `after_request` 回写 + expose_headers
- [x] 6 个后端/静态测试（先红 6 例）
- [x] 前端统一日志（不含响应体）
- [x] 文档 3 处修正（矩阵接口数、处置状态总表、O-005）
- [x] 顺带修复 E2E 清理前缀（P11-008 残留清零）
- [x] 提交 `feat(ops): Task8 请求 ID 全链路与文档口径收口`

---

## 四、Wave B：二期候选池（需 spec 增补后开工，本阶段不实现）

> 准入规则：每条候选开工前必须先在 `docs/superpowers/specs/` 增补一节（目标 / 行为契约 / 验收判据 / 数据变更 / 回滚），
> 然后才能按 Wave A 的 Task 写法拆解。**未签字的候选不得排期。**

| 候选 | 内容 | 为什么值得做 | 准入条件（必须先完成） | 影响面 |
| --- | --- | --- | --- | --- |
| B1 搜索分词与性能 | `LIKE '%kw%'` 升级为 MySQL ngram FULLTEXT 或应用层分词 + 权重排序；同时修当前 N+1（每表一条连接、每文档一次查询） | 数据量上千行后搜索慢、排序差；规格 7.2 明确"一期 LIKE"，二期正是升级点 | spec 增补"搜索质量指标"（召回/排序/耗时上限）+ 10 万行基准数据方案 | `services/search.py`、`ds_data` 表索引、前端搜索页 |
| B2 通知已读时间 | `notifications.read_at`（与 `is_read` 并存或替换）+ 未读筛选、批量已读时间统计 | 阶段十一遗留明确"延后至二期" | 数据迁移方案（新增列 + 存量回填策略）+ 通知保留期 | 模型、迁移脚本、通知页 |
| B3 文档预览升级 | docx→HTML 用已引入的 `mammoth`，PDF 用已引入的 `pdfjs-dist`，替代 iframe | 一期 iframe 受浏览器下载策略影响；依赖已在 `package.json` | 先测 3 类真实文件（含 20MB PDF）渲染与内存 | `DocumentReader.vue`、预览接口 |
| B4 WebDAV 挂载 | ❌ **关闭**（2026-12-06 拍板：无使用场景） | 已移入规格 1.2「明确不做」；将来若有需求须先出 Q3 设计 | — | — |
| B5 运维就绪 | nssm 服务实测注册 + `restore.ps1` 恢复演练 + 审计日志保留/归档（当前无裁剪，`audit_logs` 无限增长）+ 告警阈值 | 阶段十一遗留 nssm；审计表增长是真实运维风险 | 需一台目标机做实测；审计保留期由业务拍板 | `deploy/*`、`services/audit.py`、`scheduler.py` |
| B6 容量与上限 | ✅ **完成**：`MAX_EXPORT_ROWS`（默认 20 万，0=不限）+ `X-Export-Rows` / `X-Export-Hint` + 前端 toast | ~~大表导出静默截断 200 行~~ → **实测证伪**：`EXPORT_PAGE_SIZE` 是内部翻页批大小，450 行导出得 451 行（含表头） | 不设用户可见硬拦截（私有系统，拦了拿不到数据），只加防呆上限 | `table_export.py`、`routes/tables.py`、`TableView.vue` |
| B7 移动端适配 | ❌ **关闭**（2026-12-06 拍板：无移动端使用场景） | 已写入规格 1.2「明确不做」，仅保留窄窗口不破版的被动修复 | — | — |

**建议顺序（D-2 决策）:** B5 → B1 → B2 → B3，B4/B6/B7 继续挂起。

### Wave B 执行进展（2026-12-06）

| 候选 | 状态 | Spec | 提交 |
| --- | --- | --- | --- |
| B5 运维就绪 | ✅ 完成 | `2026-12-06-phase2-ops-readiness-spec.md` | `101cd22` |
| B1 搜索分词与性能 | ✅ Phase 1 完成（Phase 2 经基准判定暂不启动） | `2026-12-06-phase2-search-performance-spec.md` | `d8f5e60` |
| B2 通知已读时间 | ✅ 完成 | `2026-12-06-phase2-notification-read-at-spec.md` | `b35e73b` |
| B3 文档预览升级 | ✅ 完成 | `2026-12-06-phase2-document-preview-spec.md` | `f300243` |
| B4 WebDAV / B7 移动端 | ❌ 关闭（规格 1.2 明确不做） | — | — |
| B6 容量与上限 | ✅ 完成（防呆上限，非硬拦截） | `c8b80a1` | — |

**实测基线演进:** pytest 402 → 424（B5）→ 433（B1）→ 446（B2）→ 446（B3，纯前端）；
Vitest 37 → 51（B3 +14）；E2E 23 → 25（B3 +2）。

---

## 五、执行顺序

```text
Task1（P11-001 保密口径，阻塞）
  → Task2（P11-002 E2E 护栏，阻塞）
    → Task3（目录隔离）
      → Task4（契约语义）
        → Task5（前端真断言）
          → Task6（覆盖补齐 + 500 守卫）
            → Task7（principals 收敛）
              → Task8（可观测与文档收口）
                → tag v0.10-phase12
                  → （Wave B 需 spec 增补后再排期）
```

Task1 与 Task2 互不依赖，可并行开短分支，但**必须先于其余全部 Task 合入 main**：它们是"证据可信"的前提。

---

## 六、最终验收

- [x] 后端全量 pytest 全绿，**384 passed**（314 → 384，+70，超出 ≥30 的预期）
- [x] 前端 Vitest 全绿（13 files / 37 passed）
- [x] E2E **21 条、0 skipped、连续两轮全绿**（31.0s / 30.6s）；业务库零残留（users 5 / nodes 10 / table_meta 3）
- [x] P11-001 / P11-002 最小复现反转为期望结果（见下「出口证据」）
- [x] 路由覆盖 `no_test_reference=0`、`status_only=0`（`tests/tools/route_coverage.py`，已接入 pytest）
- [x] 复核报告 P11-001 ~ P11-017 每条有处置结论（「处置状态总表」17/17 ✅）
- [x] 计划复选框全部回写，打 tag `v0.10-phase12`，更新 `docs/superpowers/plans/README.md`

### 出口证据（本轮实测，非引用）

**P11-001 反转（探针库 `ds_system_p12v2`，用完即 DROP）:**
| 检查项 | 修复前 | 修复后 |
| --- | --- | --- |
| 树里可见保密子树 B | True | True |
| `GET /api/nodes/{B}` | 404 | **200** |
| `GET /api/nodes/{B}/children` | 404 | **200** |
| `GET /api/tables/{T}` | 404 | **200** |
| 完全无授权用户 `GET /nodes/{B}` | 404 | 404（不变，正确） |
| 完全无授权用户 `GET /tables/{T}` | 404 | 404（不变，正确） |

> 过程中发现 Task1 只改了 `confidential_visible_ancestors`，漏掉批量函数
> `confidential_ancestor_ids`（被 `build_tree` / `/children` / 搜索共用），
> 导致「树里可见、`/children` 仍 404」。已由提交 `7b3066a` 补齐，并新增 4 例回归测试。

**P11-002 反转（负向验证，未触碰业务库）:**
把守卫临时改成放行、`ensure_database` 换成间谍后调用 `reset_databases()`
→ 在第一个库名处被拦截，`AssertionError`，**未执行任何 DDL**，业务库 users 仍为 5。

**文件计数零增长:**
- `backend/uploads`：1719 → 1719（Task3 后全量 pytest + E2E 跑完不变）
- `backups/`：24 → 24
- 一次性清理历史 probe 孤儿文件 402 个（2116 → 1714）

**提交清单（阶段十二）:**
| 提交 | 内容 |
| --- | --- |
| `592b513` | Task1 保密可见性口径按有效权限统一 |
| `c903a88` | Task2 E2E 工具业务库护栏与清理白名单 |
| `725cd9c` | Task2 误删业务库事故复盘与恢复记录 |
| `dc030c0` | 破坏性脚本铁律入 AGENTS.md + pytest 环境层库名兜底 |
| `5484736` | Task3 上传与备份目录按运行时配置取值 |
| `ed57052` | Task4 403/404 语义与分页上限契约收口 |
| `33cc205` | Task5 前端可见性回归用例替换假绿断言 |
| `0408013` | Task6 路由覆盖补齐与 500 响应守卫 |
| `0c7f3d5` | Task7 授权主体列表收敛为 active 且可检索分页 |
| `88d1358` | Task8 请求 ID 全链路与文档口径收口 |
| `7b3066a` | Task1 补齐 `confidential_ancestor_ids` 有效权限口径 |

---

## 七、遗留与延后（本阶段明确不做）

| 项 | 结论 | 原因 |
| --- | --- | --- |
| 二期业务功能实现 | 本阶段不实现，只出候选池与准入 | 规格未定义二期需求，提前实现会返工 |
| WebDAV 挂载 | 挂起 | 需 Q3 级设计（并发写/锁/鉴权） |
| 移动端适配 | 挂起（规格明确不做） | 需先改规格 |
| 通知已读时间 | 挂起至 B2 获准 | 数据迁移需单独设计 |
| 搜索分词 | 挂起至 B1 获准 | 需搜索质量指标与基准数据 |
| `_require_batch_manage` 多根批次放行（O-R1） | 不修 | 当前 API 不可达（单根批次），仅记录 |
| 非 API 路径错误格式双轨（O-R4）/ 500 内 rollback 二次失败（O-R5） | 不修 | 影响面极小，记录即可 |

---

## 八、风险与回滚

| 风险 | 缓解 |
| --- | --- |
| Task 4 改 `page_size` 契约为 400，前端硬编码大值会立刻报错 | 先 grep 全部调用点并一次性同步；提交信息标注"契约变更" |
| Task 1 口径放宽造成"原本不可见变可见" | D-1 先决策并写进规格；新增树-详情一致性断言双保险 |
| Task 6 的 500 守卫会让历史被掩盖的 500 批量暴露 | 视为收益：逐个修因；禁止滥用 `allow_500` 标记 |
| Task 5 新增 E2E 引入 flaky | 只用几何量与 `activeElement` 断言；两轮连跑作为验收 |
| 整阶段回滚 | 每 Task 独立提交；`git checkout v0.10-phase12 -- backend/` 可精准捞回；前一里程碑 `v0.9-phase11` 可整体回退 |

---

## 八、补充 Task 9：导入模板与越界值 500（阶段交付后由用户反馈引入）

**类别:** 修 bug（主流程阻塞）+ 体验补强

**来源:** 项目所有者实测：「数据导入 → 服务器内部错误」；并建议「先下载当前表的模板」。

**根因（两条，均实测复现）:**
1. `field_types._to_int` / `_to_decimal` 不校验物理范围（`BIGINT` / `DECIMAL(18,4)`），
   越界值一路写库 → MySQL `1264 Out of range` → 未捕获 → 500；
2. 校验失败只回「导入校验失败，整批未写入」，前端只 toast 顶层文案，
   `detail.errors` 里的「第 N 行「列」原因」从未展示 → 用户零信息量。

**改动范围:**
1. `field_types.py`：`_to_int` 加 `BIGINT` 范围、`_to_decimal` 加 `DECIMAL(18,4)` 范围，超限抛 `FieldValueError`；
2. `table_import.py`：新增 `_summarize_errors()`（顶层 error 带行/列/原因摘要）；
   新增 `DataError` / `IntegrityError` → 400 兜底（程序 bug 仍走 500）；
3. `table_export.py` + `routes/tables.py`：新增 `GET /api/tables/{id}/template?format=xlsx|csv&sample=1`（`edit` 权限），
   响应头 `X-Template-Note` 提示附件列与日期格式；
4. 前端：`TableView` 更多菜单加**下载导入模板**；导入失败展示后端摘要 + 400 时附「可先下载模板」指引；`finally` 清空 input；
5. 权限矩阵探针补 `tables.template` 行（Task6 的覆盖守卫立刻抓到了漏网，属预期行为）。

**关键取舍:**
- 模板**默认不带示例行**（示例被忘记删除会变脏数据）；前端请求 `sample=1` 便于用户看懂格式；
- 示例行必须能被同一张表导入成功（闭环断言，避免"示例自己都不合法"）；
- 提示语**不写进文件内容**（多一行会被当数据导入），改用响应头 + toast。

**验收标准:**
1. 越界 `int` / `decimal` → 400 中文原因 + 行号列名，不再是 500；
2. 前导零整数、`DECIMAL` 边界值正常导入（避免误杀）；
3. 下载的 xlsx 模板表头与字段显示名逐字一致且无数据行；CSV 带 BOM；
4. 模板示例行可直接导入成功；浏览器端能真的下载到文件。

**实测结果:** 全量 pytest **395 passed**（384 → 395，+11）；Vitest 37 passed；
E2E **23 passed / 0 skipped**（21 → 23）；`npm run build` 1.23s；路由覆盖 65 路由 / 零引用 0。

**交付文档:** `docs/superpowers/reviews/2026-12-06-task9-import-500.md`（含遗留项：GBK CSV、xlsx 公式单元格、多 sheet）

**bite-sized 步骤:**
- [x] 复现并定位两条根因（越界值 500 / 信息量为零）
- [x] 写 5 个失败测试（越界 400、行列表定位、边界值、前导零）
- [x] 改 `field_types` 范围校验 + `table_import` 摘要与兜底
- [x] 写 6 个模板下载测试 + 实现 `build_template` 与路由
- [x] 前端按钮与失败提示 + 2 条 E2E
- [x] 补权限矩阵探针覆盖
- [x] 提交 `fix(table): Task9 导入越界值不再 500 并新增按表模板下载`
