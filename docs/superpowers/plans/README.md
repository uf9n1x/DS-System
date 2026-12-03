# DS-System 知识库实施计划总索引

- 规格：`docs/superpowers/specs/2026-12-02-ds-system-knowledge-base-design.md`
- 计划总数：6 份，共 37 个任务
- 编写日期：2026-12-02 至 2026-12-03

## 阶段一览

| 阶段 | 计划文件 | 任务数 | 交付物 |
| --- | --- | --- | --- |
| 一 | `2026-12-02-ds-system-phase1-foundation.md` | 9 | 应用工厂、双库、节点树、ACL 内核、审计、回收站内核 |
| 二 | `2026-12-03-ds-system-phase2-tables.md` | 8 | 资料表、字段设计器、行 CRUD、导入导出、附件 |
| 三 | `2026-12-03-ds-system-phase3-documents.md` | 5 | 文档上传、版本、回滚、预览、正文抽取、搜索 |
| 四 | `2026-12-03-ds-system-phase4-permissions.md` | 4 | 用户组、访问申请、通知、授权面板数据 |
| 五 | `2026-12-03-ds-system-phase5-frontend.md` | 6 | 前端主框架、分类树、表/文档页、管理页 |
| 六 | `2026-12-03-ds-system-phase6-ops.md` | 5 | 备份、定时任务、日志轮转、waitress、Windows 服务 |

## 执行顺序与依赖

```text
阶段一（地基）
  └── 阶段二（资料表）
        └── 阶段三（文档 + 搜索）
              └── 阶段四（授权协作）
                    └── 阶段五（前端）
                          └── 阶段六（运维部署）
```

每个阶段独立可验收，但**不要跳阶段**：后一阶段直接消费前一阶段的服务函数与数据表。

## 统一约定

- Python 一律使用 `.venv\Scripts\python.exe`；装包先 `.\.venv\Scripts\Activate.ps1`，再用 `uv pip install`。
- 前端命令在 `frontend` 目录执行，使用 `npm`。
- 测试库固定 `ds_system_test` / `ds_data_test`，用例结束回滚。
- 权限只走 `backend/services/acl.py`；保密判断统一用 `is_hidden_by_confidential`。
- 每个任务都有独立的 TDD 步骤与预期测试数量，完成后跑一次全量 `pytest`。
- 每完成一个 Task 必须立即 `git commit` 并回写复选框，详见仓库根 `AGENTS.md`。

## 执行方式

推荐使用 `superpowers:subagent-driven-development`：每个任务派一个新子代理，任务间做两阶段审查；也可用 `superpowers:executing-plans` 在当前会话分批执行。

## 需要你确认的关键口径

1. 祖先保密时整棵子树对无权限用户隐藏，不单独放行孙节点授权。
2. 非保密但无权限的节点作为受限叶子，只返回名称与类型。
3. 根分类仅管理员可建；资料表与文档必须挂在分类下。
4. 附件上传/删除按 `edit` 校验（属于行内容），删除表/文档节点才是 `manage`。
5. PDF 不仅禁止新版本，也禁止回滚生成新版本。
6. 前端树一次拉全量，不做懒加载；文档预览先用 iframe 原文件，`mammoth` 作为二期优化。
7. 备份为每日全量（含 uploads），备份目录固定在项目 `backups/`，异地复制由运维执行。
8. 文档白名单：可预览 `docx/pdf/txt/md/jpg/jpeg/png`；仅下载 `xlsx/csv/pptx/ppt/zip/rar/7z/tar/gz`；`.doc` 与其余类型拒收。
