# 阶段十五实施计划：左侧分类树体验重构

- 日期：2026-12-07
- 规格：`docs/superpowers/specs/2026-12-07-phase15-sidebar-ux.md`
- 前置：阶段十四完成，tag `v0.14-phase14`；基线 pytest 458 / Vitest 83 / E2E 47
- 范围：只改前端侧栏（`SideTree.vue`、`TreeNode.vue`、新增 `utils/nodeType.js`），
  **不改后端、不改接口、不改数据库**
- 分支：`main` 小步提交

> **执行说明（2026-12-07）**：阶段十六规格已取代本阶段的颜色/字体/圆角部分，
> 并明确保留类型识别、权限降噪、键盘导航、层级引导、快速筛选等交互契约。
> 这些交互项已随阶段十六 Task3 / Task8 落地，因此不单独产生功能提交；
> 原计划的 TDD 红灯步骤未单独执行，测试随承接任务补齐。

## 一、Task 拆解

### Task1 类型元数据与图标/徽章（S15-01 / S15-06，P1）

- [x] Vitest：`nodeTypeMeta()` 对 md/pdf/xlsx/docx/png/zip/table/category 的
      `badge` 与 `key` 断言（随阶段十六 Task3 补齐，未单独走红灯）
- [x] 新增 `frontend/src/utils/nodeType.js`：`nodeTypeMeta(node)` 返回
      `{ key, label, badge, tone }`，未知扩展名回退 `FILE`
- [x] `TreeNode.vue` 展开态常驻渲染类型图标 + 类型徽章
- [x] 折叠态复用同一套 `nodeTypeMeta` 图标与颜色；tooltip 改为 `名称 · 类型`
- [x] 徽章固定宽 34px、等宽字体、深色文字 + 浅底 + 描边
- [x] 承接提交：阶段十六 Task3 `65d914d`

**验收**：Vitest 全绿；E2E 侧栏同屏可见 `MD/PDF/XLS/DOC/IMG/库表`。

### Task2 权限徽章降噪（S15-02，P1）

- [x] Vitest：manage 行默认不渲染权限文本，hover 后出现；view 行始终渲染
      （随阶段十六 Task3 补齐，未单独走红灯）
- [x] `TreeNode.vue`：`manage` 默认隐藏（固定宽占位槽，避免布局跳动），
      `hover` / `focus-visible` / `active` 时显示；`view`/`edit`/`restricted` 保持常驻
- [x] 承接提交：阶段十六 Task3 `65d914d`

**验收**：Vitest 全绿；E2E 截图侧栏不再每行都是「可管理」。

### Task3 树的无障碍与键盘导航（S15-03，P1）

- [x] E2E：键盘 `ArrowDown` + 打开节点（随阶段十六 Task8 临时 Playwright 审计验证）
- [x] `SideTree.vue` 容器加 `role="tree"`；`TreeNode.vue` 行改 `role="treeitem"`，
      加 `tabindex`、`aria-level`、`aria-selected`、`aria-expanded`
- [x] 实现 `↑ ↓ ← → Home End Enter Space` 与 `scrollIntoView({block:'nearest'})`
- [x] 展开态行高 40px，移动端 44px；`:focus-visible` 2px accent 描边
- [x] 承接提交：阶段十六 Task8 `e984b59`

**验收**：E2E 全键盘完成「展开分类 → 下移 → 打开文档」，`activeElement` 始终是 `[role="treeitem"]`。

### Task4 层级引导与当前路径（S15-04，P2）

- [x] E2E 几何量：深度节点存在引导线；激活节点左竖条 2px（截图与 DOM 断言）
- [x] 按深度绘制 1px 垂直引导线 + 末层短横线，hover 提升到 `--rule-strong`
- [x] 激活节点加 2px accent 左竖条；祖先分类自动展开（仅会话内）
- [x] 深度 ≥ 4 时缩进步长 12px → 8px
- [x] 承接提交：阶段十六 Task3 `65d914d`

**验收**：E2E 几何量断言通过；截图深度 3 层级可读。

### Task5 侧栏快速筛选（S15-05，P2）

- [x] E2E：输入 `pdf` 只剩 PDF 文档与其祖先（随阶段十六 Task8 审计验证）
- [x] `SideTree.vue` 头部下增加筛选输入，纯前端过滤：名称或类型徽章匹配
- [x] 命中祖先链自动展开并高亮；未命中兄弟隐藏；无命中显示清除入口
- [x] `Esc` 清空并还焦点；筛选状态不写 localStorage
- [x] 承接提交：阶段十六 Task8 `e984b59`

**验收**：E2E 输入 `pdf` / `表` / `图片` 均能正确收敛，清除后恢复。

### Task6 阶段出口验收

- [x] 全量 pytest（预期仍 458，本阶段无后端改动）
- [x] 全量 Vitest / E2E（连续两轮）/ `npm run build`
- [x] 375 / 768 / 1440px 三档截图检查，无溢出
- [x] 对比度实测：类型徽章、权限徽章、名称文本
- [x] `backend/uploads` 零增长；业务库只读核对
- [x] 回写计划与 `plans/README.md`，打 tag `v0.15-phase15`

**出口结果（2026-12-07，复用同一代码状态的全量回归）**：
pytest **458 passed**；Vitest **86 passed / 21 files**；E2E **47 passed / 0 skipped（连续两轮）**；
`npm run build` 通过；三档截图无横向溢出；类型徽章与名称对比度 ≥ 4.5:1；
`backend/uploads` 1732 → 1732（零增长）；业务库只读统计 users 5 / nodes 13 / table_meta 3。
tag `v0.15-phase15` 指向交互项功能收口提交 `e984b59`，并在 tag 说明中标注其由阶段十六承接。

## 二、执行顺序

```text
Task1 → Task2 → Task3 → Task4 → Task5 → Task6
```

Tasks1–5 都改 `TreeNode.vue` / `SideTree.vue`，必须串行；E2E 共用固定端口，禁止并行。

## 三、风险与对策

| 风险 | 对策 |
| --- | --- |
| 侧栏信息过密 | 徽章固定宽、计数仅 hover 出现、名称单行省略 |
| 键盘导航与滚动冲突 | `preventDefault` + `scrollIntoView({block:'nearest'})` |
| 现有 E2E 依赖 `.side-tree` 文本 | 保留容器与名称文本，不改点击语义 |
| 筛选破坏层级 | 只隐藏不删 DOM，祖先链保留 |
| 颜色对比不足 | 徽章统一深字浅底描边，实测 ≥ 4.5:1 |
