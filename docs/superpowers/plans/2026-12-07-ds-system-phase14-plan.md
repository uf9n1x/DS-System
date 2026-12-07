# 阶段十四实施计划：试用问题收口

- 日期：2026-12-07
- 规格：`docs/superpowers/specs/2026-12-07-phase14-ux-and-export-fixes.md`
- 评审：`docs/superpowers/reviews/2026-12-07-phase14-spec-review.md`（有条件通过，C-1~C-5 已并入）
- 前置：阶段十三完成，tag `v0.13-phase13`；基线 pytest 454 / Vitest 67 / E2E 36
- 范围：7 条试用问题；**不改数据库结构、不新增 API 路由**
- 分支：`main` 小步提交

## 一、Task 拆解

### Task1 P14-01 弹窗输入焦点（P1）

- [x] 先写失败 E2E：新建子分类 → 打开后 `activeElement` 是输入框；不点击直接输入
- [x] `CategoryView.closeMore({ restoreFocus })`：ESC=true，外部点击/`run(action)`=false
- [x] `PromptDialog` 打开后 `nextTick` + 下一帧双重聚焦并全选
- [x] 补分类页「重命名」「删除确认」焦点用例
- [x] 提交 `fix(frontend): Task1 弹窗输入焦点被菜单抢走`

**验收**：3 条焦点 E2E 全绿；现有 ui-regression ESC 用例仍绿。

### Task2 P14-02 权限中文化（P1）

- [x] 新增 `frontend/src/utils/permission.js:permissionLabel`
- [x] `AclPanel` 的当前权限/可授范围/直接授权下拉/继承条目全部中文
- [x] 复用替换 `ContentCard`、`PermissionBadge`、`CategoryView`、`TableView`、`DocumentView`
- [x] Vitest：option value 仍英文、显示中文；继承条目中文
- [x] 提交 `feat(frontend): Task2 权限文案中文化`

**验收**：授权面板无裸 `view/edit/manage`；Vitest 新增用例全绿。

### Task3 P14-03 列表类型与来源识别（P1）

- [x] 后端批量构造 `node_id -> {filename, extension, file_kind, field_count, row_count, child_count}`，
      同时供 `build_tree()`（`/tree`）与 `node_children()`（`/children`）使用
- [x] `child_count` = 当前用户可见直接子节点数；受限节点不新增任何展示字段
- [x] 补查询次数测试：1 与 50 个子节点 SQL 次数相同
- [x] `ContentCard` 展示扩展名徽章/文件类型、`N 字段 · M 行`、`N 项`
- [x] E2E：分类页混合 md/pdf/xlsx 文档 + 一张表，卡片无需点开即可识别
- [x] 提交 `feat(node): Task3 节点展示元数据与卡片类型识别`

**验收**：`/tree` 与 `/children` 都带元数据；受限节点键集合不变；E2E 可见扩展名与字段/行数。

### Task4 P14-04 多字段资料表（P1）

- [x] 筛选区默认收起，按钮带生效条件数；面板 3 列网格、40vh 内滚动
- [x] chips 最多 2 行，超出折叠为「还有 N 个条件」
- [x] `DataTable` 改 `border-collapse: separate`；首列/操作列 sticky、不透明背景、z-index 分层
- [x] 单元格省略放内层 span，保留 title
- [x] E2E 40 字段：工具栏 ≤120px、表格顶部 ≤420px、`elementFromPoint` 命中操作按钮
- [x] 提交 `feat(frontend): Task4 多字段表格筛选收起与固定列`

**验收**：40 字段表首屏可见表格与操作列，横向滚动正常，行编辑可打开。

### Task5 P14-05 自定义中文响应头（P1）

- [x] `X-Template-Note` / `X-Export-Hint` percent-encode，并加 `*-Encoded: 1`
- [x] CORS `expose_headers` 增加四个头
- [x] 前端模板下载改带响应头，解码后 info toast；导出提示解码
- [x] pytest：头可 latin-1 编码且解码正确；`X-Export-Hint` 用 monkeypatch 阈值触发
- [x] E2E：含 attachment/date 字段的表模板下载成功
- [x] 提交 `fix(table): Task5 中文响应头编码与模板下载`

**验收**：模板下载不再 500；提示文案正确；大表导出提示不再 500。

### Task6 P14-06 导出含附件文件名（P1）

- [x] `include_attachments` 时文件名 `.zip`，普通导出仍 `.xlsx`
- [x] 菜单文案「导出含附件（ZIP）」；成功 toast 说明内容
- [x] E2E：捕获下载名 `.zip`、首 4 字节 `PK\x03\x04`；普通导出 `.xlsx`
- [x] 提交 `fix(table): Task6 含附件导出改用 zip 文件名`

**验收**：ZIP 可正常解压（pytest 既有覆盖），前端不再出现“损坏的 xlsx”。

### Task7 P14-07 只读预览与 Markdown（P1）

- [x] 安装 `markdown-it` + `dompurify`（npm，提交 lock）
- [x] `DocumentReader` 只读分支改为 `can_preview` + 扩展名判断；编辑按钮仍用 `can_edit_text`
- [x] md → 净化 HTML；txt → `<pre>`
- [x] 图片：http(s)/data URI 渲染（lazy、no-referrer）；相对路径占位提示；加载失败显示 alt
- [x] Vitest：净化 script/iframe/on*/javascript:；图片策略
- [x] E2E：view 用户可见 h1/正文/data URI 图片；script 不执行；相对图片提示
- [x] 提交 `feat(doc): Task7 只读 Markdown 预览与图片策略`

**验收**：view 用户可预览 md；admin 编辑态不变；安全断言全绿。

### Task8 阶段出口验收

- [x] 全量 pytest / Vitest / E2E / build（**pytest 458 / Vitest 83 / E2E 47 passed / build 通过**）
- [x] 业务库只读核对与 `backend/uploads` 零增长
- [x] 回写计划与 `plans/README.md`
- [x] 打 tag `v0.14-phase14`

## 二、执行顺序

```text
Task1 → Task2 → Task3 → Task4 → Task5 → Task6 → Task7 → Task8
```

Tasks5/6 都改 `TableView.vue` 与 `routes/tables.py`，必须串行；
Task4 也改 `TableView.vue`，同样串行。E2E 共用固定端口，全阶段禁止并行跑 E2E / pytest。

## 三、风险与对策

| 风险 | 对策 |
| --- | --- |
| 焦点修复破坏 ESC 收焦点用例 | `restoreFocus` 显式参数，两条路径分别测 |
| 节点元数据 N+1 | 批量映射 + 1/50 子节点查询次数测试 |
| child_count 泄漏隐藏节点 | 用可见 children 长度；受限节点键集合测试 |
| sticky 列视觉遮挡 | `elementFromPoint` + 实际点击验证 |
| Markdown XSS | DOMPurify + script/onerror/javascript: 断言 |
| 新增依赖体积 | markdown-it + dompurify，按需引入，构建体积对比 |

