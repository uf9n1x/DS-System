# DS-System 知识库实施计划总索引

- 规格：`docs/superpowers/specs/2026-12-02-ds-system-knowledge-base-design.md`
- 计划总数：19 份
- 编写日期：2026-12-02 至 2026-12-09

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
| 十二 | `2026-12-06-ds-system-phase12-plan.md` | 8 + 二期候选池 7 | 阶段十一独立复核缺陷收口（P11-001~P11-017），二期候选准入定义 |
| 十三 | `2026-12-07-ds-system-phase13-plan.md` | 6 | 一期规格欠账收口：未保存提示、导入错误报告接线、拖拽与多选上传、备份表述修正 |
| 十四 | `2026-12-07-ds-system-phase14-plan.md` | 8 | 试用问题收口：弹窗焦点、权限中文、列表类型识别、多字段表格、模板/导出下载、只读 Markdown 预览 |
| 十五 | `2026-12-07-ds-system-phase15-plan.md` | 6 | 左侧分类树体验重构：类型图标与徽章、权限降噪、键盘导航、层级引导、快速筛选 |
| 十六 | `2026-12-07-ds-system-phase16-plan.md` | 9 | Archive 视觉体系重构：暖纸墨色朱砂令牌、外壳、索引条目、表格、阅读器、认证页与浮层 |
| 十七 | `2026-12-08-ds-system-phase17-plan.md` | 6 | docx 高保真预览、Vditor 所见即所得、Markdown 插图与签名 URL |
| 十八 | `2026-12-09-ds-system-phase18-plan.md` | 4 | 行附件入口闭环：默认槽位、虚拟附件列、新增行保存后上传、附件面板增强 |
| 十九 | `2026-12-09-ds-system-phase19-plan.md` | 6 | 个人页（改密合并）、表格复选框与跨页选择、批量删除、选中导出 |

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
                                                                    └── 阶段十一独立复核（只读 Review）
                                                                          └── 阶段十二（P11 收口 + 二期启动）
                                                                                └── 二期功能（B5/B1/B2/B3/B6 完成，B4/B7 关闭）
                                                                                      └── 阶段十三（一期规格欠账收口）
```

## 阶段十一状态

- 状态：已执行（2026-12-05），已由独立复核验收（2026-12-06）
- 范围：只修阶段十缺陷与测试基座，不新增业务功能
- 结果：后端 314 passed、前端 Vitest 37 passed、E2E 16 passed 且 0 skipped
- 里程碑：`v0.9-phase11`
- 复核结论：`docs/superpowers/reviews/2026-12-06-phase11-review.md`（20 条修复成立、2 条部分成立、1 条引入回归，新增 P11-001~P11-017）

## 阶段十二状态

- 状态：**已执行并验收**（2026-12-06），Wave A 8 个 Task 全部完成
- 范围：Wave A 收口 P11 复核缺陷（8 个 Task，含 2 个 P1 阻塞项）；Wave B 只出二期候选池与准入，不实现
- 结果：后端 **384 passed**、前端 Vitest 37 passed、E2E **21 passed / 0 skipped（连续两轮）**、`npm run build` 通过
- 里程碑：`v0.10-phase12`
- 收口结论：P11-001~P11-017 **17/17 处置完毕**，无延后项（见复核报告「处置状态总表」）
- 事故记录：Task2 期间护栏测试在红灯阶段误执行 `DROP DATABASE`，业务库已从备份恢复（零数据丢失），
  复盘见 `docs/superpowers/reviews/2026-12-06-task2-business-db-incident.md`，
  铁律已写入 `AGENTS.md` 第十节
- 准入门槛：Wave A 已完成；二期候选需逐条补 spec 才能排期（顺序 B5 → B1 → B2 → B3，B4/B6/B7 挂起）

## 阶段十五状态

- 状态：**已验收**（2026-12-07），由阶段十六 Task3 / Task8 承接完成
- 范围：左侧分类树类型识别、权限降噪、键盘导航、层级引导、快速筛选
- 结果：pytest **458 passed**、前端 Vitest **86 passed / 21 files**、E2E **47 passed / 0 skipped（连续两轮）**、`npm run build` 通过
- 视觉：颜色/字体/圆角部分已由阶段十六 Archive 体系取代，交互契约继续有效
- 里程碑：`v0.15-phase15`（指向交互项收口提交 `e984b59`，tag 说明标注承接关系）

## 阶段十六状态

- 状态：**已执行并验收**（2026-12-07），9 个 Task 全部完成
- 范围：Archive 档案馆视觉体系重构，不改路由、接口、数据库与权限
- 结果：pytest **458 passed**、前端 Vitest **86 passed / 21 files**、E2E **47 passed / 0 skipped（连续两轮）**、`npm run build` 通过
- 视觉：暖纸 `#F4F0E8` + 墨色 `#1C1917` + 朱砂 `#9C3B2E`；Noto Serif SC 大标题；发丝分隔线；常规表面无玻璃模糊
- 布局：内容区全宽自适应；分类条目自动填充；表格紧凑列宽；阅读区主列铺满、版本栏固定窄栏
- 验收：`npm run test:contrast` 正文/次级/徽章均 ≥ 4.5:1；375/768/1440 三档无横向溢出；`prefers-reduced-motion` 时长归零
- 里程碑：`v0.16-phase16`

## 阶段十七状态

- 状态：**已执行并验收**（2026-12-08），Task1–Task6 全部完成
- 范围：docx 高保真预览、Markdown 所见即所得编辑、Markdown 插图（独立存储 + 签名 URL）
- 结果：pytest **484 passed**、前端 Vitest **128 passed / 24 files**、E2E **54 passed / 0 skipped**、
  `npm run test:contrast` 通过、`npm run build` 通过
- 上传与业务库：测试侧 E2E 库清理后为空、无新增 E2E 残留；验收期间检测到用户并发手工操作，
  业务库 nodes 由 13 变为 14、`backend/uploads` 由 1750 变为 1756（审计日志可查，未删除用户数据）
- 业务库只读基线：users **5** / nodes **13**（用户新增 1 个文档节点后为 14） / table_meta **3**
- 入口体积：JS **424.53 kB** / CSS **593.11 kB**；`MarkdownEditor` 独立 chunk 300.55 kB、
  `docx-preview` 独立 chunk 173.38 kB
- 视觉：1440 / 768 / 375 三档 docx、Markdown 只读、编辑与插图截图均无横向溢出；
  375 档 docx 修复了 flex 居中导致的左侧裁切
- 偏差：docx-preview 标题以带样式段落渲染而非 `<h1>`；编辑器按需加载；
  签名 URL 24 小时过期需进入文档时换签
- 里程碑建议：`v0.17-phase17`

## 阶段十八状态

- 状态：**已执行并验收**（2026-12-09），Task1–Task4 全部完成
- 范围：行附件入口闭环；不改数据库表结构、权限模型与上传白名单
- 结果：pytest **490 passed**、前端 Vitest **136 passed / 25 files**、E2E **59 passed / 0 skipped**、
  `npm run test:contrast` 通过、`npm run build` 通过
- 关键实现：`attachments.field_id` 允许 NULL 作为默认槽位；无附件字段的表自动追加虚拟“附件”列；
  新增行保存后抽屉保持打开并切到“完成”态、焦点落在上传入口；编辑行可直接上传/下载/删除；
  面板补合计大小、图片缩略图与 44px 点击目标
- 视觉：1440 / 768 / 375 三档抽屉附件区、附件面板与表格入口截图无裁切、无横向溢出
- E2E 隔离：上传落 `backend/uploads_e2e`，跑完业务 `backend/uploads` 零增长
- 业务库只读基线：users **5** / nodes **14** / table_meta **3**
- 里程碑：`v0.18-phase18`

## 阶段十九状态

- 状态：**已执行并验收**（2026-12-09），Task1–Task6 全部完成
- 范围：个人页取代独立改密页（改邮箱/改密合并）、表格首列复选框与跨页选择、
  行批量删除（附件一并清理）、选中导出（xlsx / 含附件 ZIP）；
  不改数据库表结构、权限模型与上传白名单
- 结果：pytest **533 passed**、前端 Vitest **165 passed / 27 files**、
  E2E **65 passed / 0 skipped**、`npm run build` 通过、`npm run test:contrast` 通过
- 视觉：1440 / 768 / 375 三档个人页与带 2 行选中的表格页截图均无横向溢出；
  375 档选中条换行且按钮不超出视口；复选框列固定 44px 贴左、操作列贴右不挤压；
  修复选中行右侧粘性操作列使用 8% 透明底色导致横向滚动时底层文本透出的问题
- E2E 隔离：使用 `ds_system_e2e` / `ds_data_e2e` 与 `backend/uploads_e2e`，
  跑完业务 `backend/uploads` 零增长（1756 → 1756）
- 业务库只读基线：users **5** / nodes **14** / table_meta **3**
- 截图：`frontend/test-results/phase19-task6/`（profile-*.png、table-selection-*.png）
- 里程碑建议：`v0.19-phase19`（由控制方审查后统一创建）

每个阶段独立可验收，但**不要跳阶段**：后一阶段直接消费前一阶段的服务函数与数据表。

## 统一约定

- Python 一律使用 `.venv\Scripts\python.exe`；装包先 `.\.venv\Scripts\Activate.ps1`，再用 `uv pip install`。
- 前端命令在 `frontend` 目录执行，使用 `npm`。
- 测试库固定 `ds_system_test` / `ds_data_test`，用例结束回滚。
- 权限只走 `backend/services/acl.py`；节点可见性统一走 `assert_node_visible`。
- **保密可见性只有两个入口**：单节点 `confidential_visible_ancestors`、批量 `confidential_ancestor_ids`（必须传 `user`）。
  两者都按有效权限判定，口径见规格 4.3；不要新增第三处判定（阶段十二 Task1 曾因漏改批量函数导致 `/children` 与搜索仍 404）。
- 上传/备份目录一律通过 `backend/utils/paths.py:get_upload_folder()` / `get_backup_folder()` 取值，禁止直接 import 常量。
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

## 阶段十三状态

- 状态：**已执行并验收**（2026-12-07），Task1–Task6 全部完成
- 结果：pytest **454 passed**、Vitest **67 passed / 18 files**、E2E **36 passed / 0 skipped**、
  `npm run build` 通过；`backend/uploads` 跑完零增长（1727 → 1727）
- 里程碑：`v0.13-phase13`
- 业务库基线：users 5 / nodes 13 / table_meta 3（nodes 由 10 增至 13 为用户本机手工操作，
  审计日志可查，非测试写入）
- 规格：`docs/superpowers/specs/2026-12-07-phase13-spec-gap-closure.md`
- 评审：`docs/superpowers/reviews/2026-12-07-phase13-spec-review.md`
  （结论：有条件通过；6 处修正 C-1~C-6 已并入规格。最关键两条：
  ① 上传入口是动态创建 input，E2E 抓不到，须改模板常驻；
  ② 脏标记不能用 Pinia，`router.beforeEach` 在 Pinia 安装前执行会抛异常）
- 触发原因：阶段十二结束（二期候选池清空）后逐条核对一期规格，发现 3 处写了未实现、1 处实现与规格冲突
- 范围：**只补一期规格承诺，不新增功能**
  - G1 编辑未保存离开提示（会丢数据，最高优先）
  - G2 导入错误报告下载接线（后端已生成，前端丢弃）
  - G3 文档拖拽上传 + 多选批量上传
  - G4 备份周期表述修正（纯文档，规格与实现冲突）
- 不做：树接口分页（规格未承诺）、后端契约变化、二期新功能
- 基线：pytest 454 / Vitest 51 / E2E 25（阶段十三无后端改动，pytest 预期不变）

## 一期规格闭环判定口径

**「二期候选池清空」不等于「项目完成」。** 判定项目是否完成，以规格
`2026-12-02-ds-system-knowledge-base-design.md` 逐条核对为准，不以"候选池是否有剩余"为准。

## 阶段十四状态

- 状态：**已执行并验收**（2026-12-07），Task1–Task8 全部完成
- 结果：pytest **458 passed**、Vitest **83 passed / 21 files**、E2E **47 passed / 0 skipped**、
  `npm run build` 通过；`backend/uploads` 跑完零增长（1727 → 1727）
- 里程碑：`v0.14-phase14`
- 业务库基线：users 5 / nodes 13 / table_meta 3（nodes 变化为用户本机手工操作）
- 修复：弹窗焦点被抢、权限英文文案、列表类型不可辨、多字段表格筛选淹没、模板下载 500、
  含附件导出命名错误、只读用户无法预览 Markdown
