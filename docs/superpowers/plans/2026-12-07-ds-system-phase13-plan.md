# 阶段十三实施计划：一期规格欠账收口

- 日期：2026-12-07
- 规格：`docs/superpowers/specs/2026-12-07-phase13-spec-gap-closure.md`
- 前置：阶段十二完成，tag `v0.12-phase2-b6`；基线 pytest 454 / Vitest 51 / E2E 25
- 规格评审：**已通过**（`reviews/2026-12-07-phase13-spec-review.md`），6 处修正已并入规格
- 范围：**只补一期规格承诺，不新增功能**
- 分支：`main` 小步提交（改动集中在 `frontend/`，符合 AGENTS.md 第四节）

## 一、范围与边界

**In**：`frontend/src`、`frontend/e2e`、`frontend/tests`、规格文档 11 节表述修正

**Out**：
- 树接口分页（规格未承诺，节点数上千再评估）
- 后端任何契约变化（G2 后端已就绪）
- 二期新功能

## 二、Task 拆解

### Task1 G4 规格 11 备份表述修正（纯文档，先做）

- [x] 规格 11「上传目录每周增量备份」改为「每日全量 zip 含 uploads」
- [x] 说明为何不做每周增量（每日全量已覆盖且更强）
- [x] 提交 `docs(spec): Task1 修正备份周期表述与实现一致`

**验收**：规格 11 与 `backup.py:_add_uploads()` 行为一致，无矛盾表述。

### Task2 G1 未保存提示（最高优先，会丢数据）

- [x] 先写失败 E2E：编辑 md → 点侧栏 → 期望弹窗（当前无弹窗，必红）
- [x] 新增 `frontend/src/utils/dirty.js`：**模块级单例**（`ref(new Set())`），不依赖 Pinia
      （评审 C-3：`router.beforeEach` 在 Pinia 安装前执行，用 `useUiStore()` 会抛
      `getActivePinia() was called but there was no active Pinia`）
- [x] `DocumentReader.vue` 编辑态接入：内容变更 → `markDirty`，保存成功 → `markClean`
- [x] 路由守卫：`router.beforeEach` 检查脏标记，脏则 `window.confirm()`（守卫内不能用 Pinia）
- [x] **第三条拦截路径**（评审 C-2）：`DocumentReader.vue` 的
      `watch(() => props.version?.id)` 里先判脏，脏则 `ui.confirm`，取消则不切换版本
- [x] `beforeunload` 兜底（标签页关闭/刷新）；**注意浏览器不允许自定义文案**（评审 S-4）
- [x] 行编辑抽屉（`RowDrawer.vue`）：打开时对 `values` 做 `JSON.stringify` 快照，
      `submit`/`close` 时比较（评审 S-2）
- [x] 补 E2E 三条：留在本页 / 放弃离开 / 保存后不拦截（实做 4 条）
- [x] 提交 `feat(frontend): Task2 编辑未保存离开提示`

**验收**：三条 E2E 全绿；保存成功后跳转不弹窗（防误拦）。

### Task3 G2 导入错误报告下载接线（后端已就绪）

- [x] 先写失败 E2E：导入含非法值文件 → 期望「下载错误报告」可见（当前不可见，必红）
- [x] `TableView.vue:onImport` catch 分支读取 `detail.report`
- [x] base64 → Blob → `saveBlob()`（`api/client.js:118` 已存在），文件名 `导入错误_<表名>_<时间戳>.xlsx`
- [x] pytest 补一例：`detail.report` base64 解码后以 `PK` 开头（评审 C-4）
- [x] 保留原有摘要 toast（报告是补充，不是替代）
- [x] 补 Vitest：`detail.report` 存在时展示入口、不存在时不展示
- [x] 提交 `feat(frontend): Task3 导入失败可下载错误报告`

**验收**：下载的文件能被 `openpyxl` 打开，含错误行号列。

### Task4 G3 多选批量上传

- [x] 先写失败 E2E：一次选 3 个文件 → 期望 3 个文档（当前只能 1 个，必红）
- [x] **把动态创建 input 改为模板常驻隐藏 input**（评审 C-1）：
      `CategoryView.vue:311` 现为 `document.createElement('input')`，
      Playwright `setInputFiles` 抓不到未挂载的 input，E2E 写不出来。
      改为 `<input ref="fileInput" type="file" multiple class="sr-only" @change="onFilesChosen">`，
      与 `AttachmentPanel.vue:45` 既有写法一致
- [x] 串行上传 + 进度 `正在上传 3/10`，结束汇总 `成功 N / 失败 M`
- [x] 单个失败不中断其余；**部分成功是预期行为**，汇总文案写明「已成功 N 个不会回滚」
      （评审 C-5：与导入的"全有或全无"语义不同）
- [x] 不检查重名（允许同名文档，与单文件上传一致）
- [x] 提交 `feat(frontend): Task4 文档多选批量上传`

**验收**：3 个文件 → 3 条文档；其中 1 个非法扩展名 → 2 成功 1 失败且有提示。

### Task5 G3 拖拽上传（条目新版本 + 分类批量）

- [x] 先写失败 E2E：`dispatchEvent('drop')` 同名文件到文档条目 → 期望版本 +1（当前无反应，必红）
- [x] `DocumentView.vue` 版本区作为 drop 目标，`dragover` 高亮
      （`outline: 2px dashed var(--accent)` + 文案「松开以上传新版本」，评审 S-3）
- [x] 单文件 + 扩展名一致 → 上传新版本；不一致 → 提示不改版本
- [x] `CategoryView.vue` 空白区作为 drop 目标 → 复用 Task4 的批量上传逻辑
- [x] 提交 `feat(frontend): Task5 拖拽上传新版本与批量建档`

**验收**：拖拽同名文件版本 +1；拖拽 `.txt` 到 `.docx` 文档 → 提示且版本不变。

### Task6 阶段出口验收

- [x] 全量 pytest（**454 passed**，本阶段无后端实现改动）
- [x] 全量 Vitest（**67 passed / 18 files**，基线 51 + 新增 16）
- [x] 全量 E2E（**36 passed / 0 skipped**，基线 25 + 新增 11；跑完 `backend/uploads` 零增长）
- [x] `npm run build` 通过
- [x] 业务库基线核对（users 5 / nodes 13 / table_meta 3）
      —— 说明：nodes 由 10 变为 13 是用户在本机手工操作业务应用所致（审计日志 10:03–10:23，
      非测试写入），经用户确认后作为新基线；本阶段未对业务库做任何写操作。
- [x] `backend/uploads` 零增长（1727 → 1727；另修复 E2E 文档标题未带 `E2E` 前缀导致
      清理钩子漏删文件的缺陷，并把本阶段产生的 40 个孤儿文件备份后清除）
- [x] 回写本计划复选框与 `plans/README.md`
- [x] 打 tag `v0.13-phase13`

## 三、执行顺序与依赖

```text
Task1（文档，10 分钟）
  └── Task2（G1 未保存提示，最高优先）
        └── Task3（G2 错误报告接线，独立）
              └── Task4（G3 多选上传）
                    └── Task5（G3 拖拽，复用 Task4 逻辑）
                          └── Task6（出口验收 + tag）
```

Task2/Task3 相互独立，可并行；Task5 依赖 Task4 的批量上传函数。

## 四、风险与对策

| 风险 | 对策 |
| --- | --- |
| 路由守卫误拦（保存后仍弹窗） | 保存回调先清脏标记；专门补一条 E2E 断言"保存后跳转无弹窗" |
| `beforeunload` 无法自定义文案 | 文案由路由守卫负责，`beforeunload` 只做通用拦截 |
| 批量上传部分失败 | 逐个上传 + 最终汇总；UI 明示"已成功的不会回滚" |
| 拖拽 E2E 不稳定 | 用 `dispatchEvent('drop', { dataTransfer })` 直接触发，不模拟鼠标轨迹 |
| 路由守卫里 Pinia 未激活 | 脏标记用模块级 `ref`，守卫内用 `window.confirm()`（评审 C-3） |
| 动态 input 无法被 E2E 定位 | 改为模板常驻 input（评审 C-1） |
