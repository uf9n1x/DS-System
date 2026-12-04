# 阶段十一验收记录

- 日期：2026-12-05
- 范围：阶段十一 8 个 Task 的 DoD 证据
- 约束：本轮只补证据与文档，未改业务代码

## 一、验证基线

| 项目 | 命令 | 结果 |
| --- | --- | --- |
| 后端 | `.\.venv\Scripts\python.exe -m pytest -q` | 314 passed |
| 前端单测 | `npm run test:unit`（`frontend`） | 37 passed（13 文件） |
| E2E | `$env:DS_ADMIN_PASSWORD=***; npx playwright test`（`frontend`） | 16 passed，0 skipped |
| 前端构建 | `npm run build`（`frontend`） | 通过 |

## 二、缺陷复核

| 缺陷 | 复核方式 | 结果 |
| --- | --- | --- |
| P10-001 保密祖先越权 | `tests/test_confidential_visibility.py` | 4 组用例通过，表/行/导出/文档/下载/预览/附件/ACL/回收站均 404 |
| P10-002 根页新建分类 | `frontend/tests/phase11.spec.js` | 非管理员根页无“新建分类” |
| P10-003 整数 0/1 变布尔 | `tests/test_table_rows.py`、`tests/test_table_export.py` | 列表保持 int，xlsx 单元格为数值 |
| P10-004 edit 改名文档 | `tests/test_documents_api.py` | edit 改名 200，分类/表仍 403 |
| P10-005 非法分页 | `tests/test_error_handling.py` 等 | rows/notifications/recycle/audit 均 400 |
| P10-006 分类菜单 ESC | `frontend/tests/phase11.spec.js` | ESC 关闭并归还焦点 |
| P10-007 只读附件写入口 | `frontend/tests/attachment-panel.spec.js` | 只读无上传/删除 |
| P10-008 manage 授权面板 | `tests/test_nodes_api.py` | principals 接口 manage 200 / view 403 |
| P10-009 附件表导入 | `tests/test_table_import.py` | 缺附件列可导入，缺文本列仍 400 |
| P10-010 下载回退名 | `tests/test_documents_api.py`、`tests/test_attachments.py` | 回退名非空且带扩展名 |
| P10-011 重复 charset | `tests/test_table_export.py`、`tests/test_documents_api.py` | 单 charset |
| P10-012 附件文件残留 | `tests/test_tables_api.py` | 彻底删除后文件不存在 |
| P10-013 审批授权审计 | `tests/test_access_requests.py` | 存在 `node.acl.grant`，detail 含来源与申请 ID |
| P10-014 未捕获异常 | `tests/test_error_handling.py` | 500 带 `X-Request-Id` 与结构化日志 |
| P10-015 405 英文文案 | `tests/test_error_handling.py` | 中文“请求方法不被允许” |
| P10-016 390px 用户行 | `frontend/src/views/AdminUsersView.vue` | 767px 以下两行网格，操作常显 |
| P10-017 390px 回收站按钮 | `frontend/src/views/RecycleBinView.vue` | 按钮单行，批次卡纵向排列 |
| P10-018 E2E 审批跳过 | `frontend/e2e/smoke.spec.js` | 0 skipped，批准后申请人可访问 |
| P10-019 E2E 污染业务库 | `backend/scripts/e2e_cleanup.py` | 独立库 + 物理清理 |
| P10-020 断言强度 | AST 扫描 `tests/test_*.py` | status-only / no-assert 均为 0 |
| P10-021 设计页门控 | `frontend/tests/designer.spec.js` | view 用户重定向 |
| P10-022 只读“新版本” | `frontend/tests/phase11.spec.js` | 只读无按钮 |
| P10-023 类型下拉 | `frontend/tests/phase11.spec.js` | 无损类型可提交 |

## 三、权限矩阵

- 证据：`docs/superpowers/reviews/2026-12-05-phase11-permission-matrix.md`
- 生成命令：

```powershell
.\.venv\Scripts\python.exe -m backend.scripts.permission_matrix_probe
```

- 探针库：`ds_system_p11probe` / `ds_data_p11probe`，一次性，不写业务库。
- 覆盖：67 个接口 × 8 角色，无“未确认”格。

关键结论：

- 管理员全接口 200/201；普通角色对 admin 接口统一 403。
- `mgr/ed/ro` 按 manage/edit/view 分档：建表/授权仅 `mgr` 可用，行写入 `mgr/ed` 可用，`ro` 只读。
- `none/hidden` 对保密子树详情、子节点均 404；`hidden` 仅能看到已授权的保密节点自身。
- `pending/disabled` 无法登录，记 `N/A`。

## 四、环境与数据

| 项目 | 状态 |
| --- | --- |
| 业务库 E2E 残留 | 0 用户 / 0 组 / 0 节点 |
| 清理前备份 | `backups/ds_backup_20261204_122043.zip` |
| 旧物理表 | `ds_data.t_089855fa` 已删除 |
| 当前物理表 | 3 张，均有 `table_meta` 引用 |

## 五、提交记录

| 提交 | 内容 |
| --- | --- |
| `a13cb72` | 阶段十一计划 |
| `af11ea2` | Task1 E2E 独立库与断言强度 |
| `b8578df` | Task2 保密祖先统一门控 |
| `e507dc7` | Task3 整数序列化与附件表导入 |
| `3c405b0` | Task4 文档改名、附件只读与授权主体 |
| `4cf9dea` | Task5 分页、下载头与错误处理 |
| `4710668` | Task6 附件清理与审批审计 |
| `dac62dc` | Task7 权限门控与窄屏布局 |
| `fb8264d` | Task8 断言收尾与旧表清理 |
| `13da6ab` | 清理脚本测试与范围确认 |
| 待提交 | 验收证据、矩阵探针与覆盖测试 |

## 六、遗留

- 搜索分词、通知已读时间、nssm 服务注册按计划延后。
- 移动端适配明确不做，仅保留窄窗口可用性修复。
