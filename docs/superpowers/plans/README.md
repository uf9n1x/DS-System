# DS-System 知识库实施计划总索引

- 规格：`docs/superpowers/specs/2026-12-02-ds-system-knowledge-base-design.md`
- 计划总数：11 份
- 编写日期：2026-12-02 至 2026-12-05

## 阶段一览

| 阶段 | 计划文件 | 任务数 | 交付物 |
| --- | --- | --- | --- |
| 一 | `2026-12-02-ds-system-phase1-foundation.md` | 9 | 应用工厂、双库、节点树、ACL 内核、审计、回收站内核 |
| 二 | `2026-12-03-ds-system-phase2-tables.md` | 8 | 资料表、字段设计器、行 CRUD、导入导出、附件 |
| 三 | `2026-12-03-ds-system-phase3-documents.md` | 5 | 文档上传、版本、回滚、预览、正文抽取、搜索 |
| 四 | `2026-12-03-ds-system-phase4-permissions.md` | 4 | 用户组、访问申请、通知、授权面板数据 |
| 五 | `2026-12-03-ds-system-phase5-frontend.md` | 6 | 前端主框架、分类树、表/文档页、管理页 |
| 六 | `2026-12-03-ds-system-phase6-ops.md` | 5 | 备份、定时任务、日志轮转、waitress、Windows 服务 |
| 七 | `2026-12-03-ds-system-phase7-hardening.md` | 9 | 清理旧路由/旧模型、契约测试、权限矩阵、强制改密、统一反馈、E2E |
| 八 | `2026-12-03-ds-system-phase8-ui-redesign.md` | 10 | Arctic Glass 设计系统、全页面体验重构、动效、响应式、视觉验收 |
| 九 | `2026-12-04-ds-system-phase9-review-fixes.md` | 12 | 深度 review 修复：鉴权下载、会话失效、可见性、附件闭环、审批页、心跳、通知分页、待办 |
| 十 | `2026-12-04-ds-system-phase10-deep-review.md` | 8 | 全量深度 Review：权限矩阵、契约一致性、交互分支、二进制链路、数据一致性、错误处理、视觉密度、测试有效性 |
| 十一 | `2026-12-05-ds-system-phase11-review-fixes.md` | 8 | 按 Review 结论修复 23 条缺陷、E2E 独立库、断言强度、旧表清理 |

## 执行顺序与依赖

```text
阶段一（地基）
  └── 阶段二（资料表）
        └── 阶段三（文档 + 搜索）
              └── 阶段四（授权协作）
                    └── 阶段五（前端）
                          └── 阶段六（运维部署）
                                └── 阶段七（稳定化与契约硬化）
                                      └── 阶段八（前端体验重构）
                                                  └── 阶段九（Review 修复）
                                                        └── 阶段十（全量深度 Review）
                                                              └── 阶段十一（按 Review 结论开发）
                                                                    └── 二期功能（待定）
```

## 阶段十一状态

- 状态：已执行（2026-12-05）
- 范围：只修阶段十缺陷与测试基座，不新增业务功能
- 结果：后端 310+ passed、前端 Vitest 37 passed、E2E 16 passed 且 0 skipped
- 里程碑：`v0.9-phase11`

每个阶段独立可验收，但**不要跳阶段**：后一阶段直接消费前一阶段的服务函数与数据表。

## 统一约定

- Python 一律使用 `.venv\Scripts\python.exe`；装包先 `.\.venv\Scripts\Activate.ps1`，再用 `uv pip install`。
- 前端命令在 `frontend` 目录执行，使用 `npm`。
- 测试库固定 `ds_system_test` / `ds_data_test`，用例结束回滚。
- 权限只走 `backend/services/acl.py`；受保护判断统一用 `is_hidden_by_confidential`。
- 每个任务都有独立的 TDD 步骤与预期测试数量，完成后跑一次全量 `pytest`。
- 每完成一个 Task 必须立即 `git commit` 并回写复选框，详见仓库根 `AGENTS.md`。

## 执行方式

推荐使用 `superpowers:subagent-driven-development`：每个任务派一个新子代理，任务间做两阶段审查；也可用 `superpowers:executing-plans` 在当前会话分批执行。

## 需要你确认的关键口径

1. 祖先受保护时整棵子树对无权限用户隐藏，不单独放行孙节点授权。
2. 非受保护但无权限的节点作为受限叶子，只返回名称与类型。
3. 根分类仅管理员可建；资料表与文档必须挂在分类下。
4. 附件上传/删除按 `edit` 校验（属于行内容），删除表/文档节点才是 `manage`。
5. PDF 不仅禁止新版本，也禁止回滚生成新版本。
6. 前端树一次拉全量，不做懒加载；文档预览先用 iframe 原文件，`mammoth` 作为二期优化。
7. 备份为每日全量（含 uploads），备份目录固定在项目 `backups/`，异地复制由运维执行。
8. 文档白名单：可预览 `docx/pdf/txt/md/jpg/jpeg/png`；仅下载 `xlsx/csv/pptx/ppt/zip/rar/7z/tar/gz`；`.doc` 与其余类型拒收。
9. 一期旧路由 `/api/data`、`/api/files`、`/api/users` 与旧模型直接删除，不做兼容层。
10. 真实业务库旧表只通过显式 `cleanup_legacy.py --yes` 清理，清理前必须先备份。
11. 强制改密是阶段七必交付：未改密用户只能访问认证白名单。
12. 前端视觉方向定为 Arctic Glass：现代轻快的蓝白径向光雾 + 毛玻璃外壳；展示字 Manrope，中文正文 Noto Sans SC，数字 JetBrains Mono。
13. 阶段七完成前不启动二期功能；阶段八完成前不做新业务页面。
14. 前端反馈统一使用 toast / confirm / prompt，禁止 `window.alert`。
