# 阶段十三实施计划：一期规格欠账收口

- 日期：2026-12-07
- 规格：`docs/superpowers/specs/2026-12-07-phase13-spec-gap-closure.md`
- 前置：阶段十二完成，tag `v0.12-phase2-b6`；基线 pytest 454 / Vitest 51 / E2E 25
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

- [ ] 先写失败 E2E：编辑 md → 点侧栏 → 期望弹窗（当前无弹窗，必红）
- [ ] 新增 `frontend/src/utils/dirty.js`：`useDirtyGuard` 组合式函数（`markDirty` / `markClean` / `isDirty`）
- [ ] `DocumentReader.vue` 编辑态接入：内容变更 → `markDirty`，保存成功 → `markClean`
- [ ] 路由守卫：`router.beforeEach` 检查全局脏标记，脏则 `ui.confirm`
- [ ] `beforeunload` 兜底（标签页关闭/刷新）
- [ ] 行编辑抽屉（`RowDrawer.vue`）同样接入
- [ ] 补 E2E 三条：留在本页 / 放弃离开 / 保存后不拦截
- [ ] 提交 `feat(frontend): Task2 编辑未保存离开提示`

**验收**：三条 E2E 全绿；保存成功后跳转不弹窗（防误拦）。

### Task3 G2 导入错误报告下载接线（后端已就绪）

- [ ] 先写失败 E2E：导入含非法值文件 → 期望「下载错误报告」可见（当前不可见，必红）
- [ ] `TableView.vue:onImport` catch 分支读取 `detail.report`
- [ ] base64 → Blob → `saveBlob()`，文件名 `导入错误_<表名>_<时间戳>.xlsx`
- [ ] 保留原有摘要 toast（报告是补充，不是替代）
- [ ] 补 Vitest：`detail.report` 存在时展示入口、不存在时不展示
- [ ] 提交 `feat(frontend): Task3 导入失败可下载错误报告`

**验收**：下载的文件能被 `openpyxl` 打开，含错误行号列。

### Task4 G3 多选批量上传

- [ ] 先写失败 E2E：一次选 3 个文件 → 期望 3 个文档（当前只能 1 个，必红）
- [ ] 上传入口 `<input type="file">` 加 `multiple`
- [ ] 串行上传 + 进度 `正在上传 3/10`，结束汇总 `成功 N / 失败 M`
- [ ] 单个失败不中断其余（与导入的"全有或全无"语义不同，UI 需说明）
- [ ] 提交 `feat(frontend): Task4 文档多选批量上传`

**验收**：3 个文件 → 3 条文档；其中 1 个非法扩展名 → 2 成功 1 失败且有提示。

### Task5 G3 拖拽上传（条目新版本 + 分类批量）

- [ ] 先写失败 E2E：`dispatchEvent('drop')` 同名文件到文档条目 → 期望版本 +1（当前无反应，必红）
- [ ] `DocumentView.vue` 版本区作为 drop 目标，`dragover` 高亮
- [ ] 单文件 + 扩展名一致 → 上传新版本；不一致 → 提示不改版本
- [ ] `CategoryView.vue` 空白区作为 drop 目标 → 复用 Task4 的批量上传逻辑
- [ ] 提交 `feat(frontend): Task5 拖拽上传新版本与批量建档`

**验收**：拖拽同名文件版本 +1；拖拽 `.txt` 到 `.docx` 文档 → 提示且版本不变。

### Task6 阶段出口验收

- [ ] 全量 pytest（预期仍 454，本阶段无后端改动）
- [ ] 全量 Vitest（预期 51 + 新增）
- [ ] 全量 E2E（预期 25 + 新增，且零残留）
- [ ] `npm run build` 通过
- [ ] 业务库基线不变（users 5 / nodes 10 / table_meta 3）
- [ ] `backend/uploads` 零增长
- [ ] 回写本计划复选框与 `plans/README.md`
- [ ] 打 tag `v0.13-phase13`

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
| 拖拽 E2E 不稳定 | 用 `dispatchEvent` 直接触发，不模拟真实鼠标轨迹 |
