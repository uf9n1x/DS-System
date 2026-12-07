# 阶段十六实施计划：Archive 视觉体系重构

- 日期：2026-12-07
- 规格：`docs/superpowers/specs/2026-12-07-phase16-visual-identity.md`
- 前置：阶段十四完成，tag `v0.14-phase14`；基线 pytest 458 / Vitest 83 / E2E 47
- 范围：前端视觉与样式；**不改路由、接口、数据库、业务逻辑**
- 分支：`main` 小步提交，每 Task 一个提交

## 一、Task 拆解

### Task1 设计令牌与基础层

- [x] 安装 `@fontsource/noto-serif-sc`、`@fontsource/source-serif-4`（提交 lock）
- [x] 重写 `frontend/src/styles/tokens.css`：纸面/墨色/朱砂 + 新字阶/圆角/阴影/动效
- [x] `style.css`：新 body 字体、焦点环、滚动条、selection
- [x] `AtmosphereBackdrop.vue`：去蓝/青光雾与 blur，改暖纸 + 径向 + 2.5% 噪点
- [x] `main.js` 引入新字体（只引 600/700）
- [x] 提交 `feat(frontend): Task1 Archive 设计令牌与基础层`

**验收**：页面底色/字色/焦点环变化；无 `backdrop-filter` 常规表面；build 通过。

### Task2 外壳：顶栏 / 侧栏 / 面包屑

- [x] `TopBar.vue`：纸面 95% + 底部发丝线；Logo 改墨框衬线 DS；搜索框 10px 圆角
- [x] `AppLayout.vue`：内容区最大宽 1280、留白 32–40
- [x] `SideTree.vue`：纸面底 + 右发丝线，去玻璃圆角
- [x] `Breadcrumb.vue`：mono 分隔符、当前项衬线
- [x] 提交 `feat(frontend): Task2 Archive 外壳与导航`

**验收**：顶栏/侧栏/面包屑无玻璃、无蓝渐变；截图对比。

### Task3 侧栏类型体系与权限降噪（吸收阶段十五 S15-01/02/04/06）

- [x] 新增 `frontend/src/utils/nodeType.js`：`nodeTypeMeta(node)`
- [x] `TreeNode.vue` 展开态常驻类型图标 + 文本徽章（`MD/PDF/XLS/DOC/IMG/库表`）
- [x] 权限徽章：`manage` 默认隐藏、hover/激活显示；`view/edit/受限` 常驻
- [x] 层级引导线 + 激活 2px 朱砂竖条 + 深度 ≥4 缩进步长 8px
- [x] 折叠态复用同一套图标；tooltip 改 `名称 · 类型`
- [x] 提交 `feat(frontend): Task3 侧栏类型体系与权限降噪`

**验收**：同屏可读 6 种类型徽章；侧栏不再每行「可管理」。

### Task4 分类页与内容卡片

- [x] `ContentCard.vue`：索引条目化（左 2px 类型竖条、1px 边框、无阴影）
- [x] `CategoryView.vue`：工具栏/筛选/空态/骨架屏按新规范；≥1280px 两列
- [x] `EmptyState.vue`：衬线标题 + 一句说明 + 主按钮
- [x] 提交 `feat(frontend): Task4 分类页与索引条目`

**验收**：分类页无大圆角卡片堆叠；hover 只加深边框与竖条。

### Task5 资料表页与抽屉

- [x] `TableView.vue`：工具栏、筛选面板、错误条、分页按新规范
- [x] `DataTable.vue`：表头纸沉色 + mono 大写；去斑马纹；hover 朱砂 6%
- [x] `RowDrawer.vue` / `TableWizardDrawer.vue`：纸面浮层 + 1px 边框 + 阴影
- [x] 内容区全宽自适应：去掉 1280 上限，条目自动填充、表格紧凑列宽
- [x] 提交 `feat(frontend): Task5 资料表与抽屉`

**验收**：40 字段表仍保持首屏可见与 sticky 列；无玻璃模糊。

### Task6 文档页与阅读器

- [x] `DocumentView.vue`：标题衬线、版本时间线新样式
- [x] `DocumentReader.vue`：纸面阅读器；Markdown 正文衬线 16.5/1.9、主列铺满（行宽上限 1080px）
- [x] `VersionTimeline.vue`：1px 竖线 + 圆点，当前版朱砂实心
- [x] 提交 `feat(frontend): Task6 文档阅读器`

**验收**：阅读区长文可读性提升；Markdown/PDF/DOCX 预览表面统一。

### Task7 认证页 / 对话框 / Toast / 管理页

- [x] `AuthShell.vue` / `LoginView.vue` / `RegisterView.vue` / `ChangePasswordView.vue`：新品牌构图
- [x] `ConfirmDialog.vue` / `PromptDialog.vue` / `AppToaster.vue`：新浮层规范
- [x] 管理页/回收站/搜索/通知：统一表格、表单、空态
- [x] 附件/成员/授权/冲突浮层统一纸面表面
- [x] 提交 `feat(frontend): Task7 认证页与浮层统一`

**验收**：登录页无蓝渐变 Logo；所有浮层同一套表面。

### Task8 无障碍、响应式与视觉验收

- [x] 侧栏键盘导航与筛选（吸收阶段十五 S15-03/05）
- [x] 全站 `:focus-visible` 2px accent + 2px offset 抽查
- [x] 375 / 768 / 1440px 三档截图；无溢出、无遮挡
- [x] 对比度脚本校验（正文/次级/徽章 ≥ 4.5:1）
- [x] `prefers-reduced-motion` 下无动画
- [x] 提交 `feat(frontend): Task8 无障碍与响应式收口`

**验收**：三档截图通过；键盘可完成侧栏浏览与打开。

### Task9 阶段出口验收

- [x] 全量 pytest / Vitest / E2E（连续两轮）/ `npm run build`
- [x] 色值检索：组件内无硬编码主题色
- [x] `backend/uploads` 零增长；业务库只读核对
- [x] 回写计划与 `plans/README.md`，打 tag `v0.16-phase16`

**出口结果（2026-12-07）**：pytest 458 passed；Vitest 86 passed / 21 files；
E2E 47 passed / 0 skipped（连续两轮）；`npm run build` 通过；
`backend/uploads` 1732 → 1732（零增长）；业务库只读统计 users 5 / nodes 13 / table_meta 3。

**实施偏差（按用户追加要求）**：取消内容区 1280px 上限，改为全宽自适应；
分类页索引条目按 340px 最小宽自动填充；表格紧凑列固定宽、文本列吸收剩余空间；
文档阅读区占满主列（行宽上限 1080px），版本栏固定 `clamp(240px,20vw,300px)`。

## 二、执行顺序

```text
Task1 → Task2 → Task3 → Task4 → Task5 → Task6 → Task7 → Task8 → Task9
```

Task1 必须先完成，后续所有 Task 依赖新令牌。Tasks2–7 可按页面并行讨论，但**提交串行**。

## 三、风险与对策

| 风险 | 对策 |
| --- | --- |
| 字体体积 | unicode-range 分包 + 只引 600/700 + `font-display: swap` |
| 遗漏硬编码色 | Task1 后先全局检索旧色值，逐文件替换 |
| E2E 选择器失效 | 只改样式与类名，不动 `data-test` / `aria-label` / 文案 |
| 视觉回归难比较 | 每个 Task 保存 before/after 截图到 `frontend/test-results` |
| 一次改太多 | 每 Task 独立提交，可单独 revert |
