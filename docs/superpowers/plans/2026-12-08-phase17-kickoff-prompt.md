# 阶段十七开工提示词（复制到新会话）

> 用途：在新会话里粘贴下面整段内容，即可按计划开工。
> 计划文件：`docs/superpowers/plans/2026-12-08-ds-system-phase17-plan.md`
> 规格文件：`docs/superpowers/specs/2026-12-08-phase17-docx-preview-md-editor.md`

---

```text
你在 DS-System 项目上继续开发。仓库根目录：D:\Mytools\Code_editor\All_code_project\other\DS-System\

【本次任务】
执行阶段十七：docx 高保真预览 + Markdown 所见即所得编辑（含插图）。

【第一步，必须先做，不许跳过】
1. 读 AGENTS.md 全文，它是本项目最高优先级规范。
2. 读规格：docs/superpowers/specs/2026-12-08-phase17-docx-preview-md-editor.md
3. 读计划：docs/superpowers/plans/2026-12-08-ds-system-phase17-plan.md
4. 读现有实现，不要凭记忆改：
   frontend/src/components/DocumentReader.vue
   frontend/src/utils/preview.js
   frontend/src/utils/markdown.js
   frontend/src/views/DocumentView.vue
   frontend/src/store/document.js
   frontend/src/api/documents.js
   backend/routes/documents.py
   backend/services/documents.py
   backend/models/document.py
5. 读现有测试，确认断言口径：
   frontend/tests/preview.spec.js
   frontend/tests/document.spec.js
   frontend/tests/dirty.spec.js
   frontend/tests/phase14-task7.spec.js
   frontend/e2e/smoke.spec.js
   frontend/e2e/phase13.spec.js
   frontend/e2e/ui-regression.spec.js
   tests/test_documents.py
   tests/test_documents_api.py

【执行方式】
用 superpowers:subagent-driven-development：每个 Task 派一个新子代理，
任务间做两阶段审查。必须严格按计划里的 Task 顺序与 Step 执行，不许合并、不许跳步。

依赖关系（决定并行）：
- Task1（docx）与 Task3（图片后端）互不依赖，可并行
- Task2（Vditor 组件）与 Task3 可并行
- Task4 必须等 Task2 + Task3 都完成
- Task5 等 Task4
- Task6 最后跑

【环境铁律】
- Windows + PowerShell 7：所有 shell 命令显式 shell='pwsh'，禁止 cmd/bash。
- Python 一律 .\.venv\Scripts\python.exe；前端命令在 frontend 目录，用 npm。
- pytest 必须串行，禁止 -n / xdist。
- 业务库 ds_system / ds_data 只允许 SELECT。
- E2E 只用 ds_system_e2e / ds_data_e2e；E2E 造数标题必须带 E2E 前缀。
- 前端 E2E 用 .\node_modules\.bin\playwright.cmd（npx 偶发缺包）。

【E2E 环境变量】
$env:DS_ADMIN_PASSWORD='<管理员密码>'
$env:E2E_SYSTEM_DB="ds_system_e2e"
$env:E2E_DATA_DB="ds_data_e2e"
在 frontend 目录执行 .\node_modules\.bin\playwright.cmd test --workers=1

【当前基线，任何改动后不得降低】
pytest 464 passed
Vitest 86 passed / 21 files
E2E 51 passed / 0 skipped，跑完 backend/uploads 零增长
npm run build 通过
业务库 users 5 / nodes 13 / table_meta 3（只读核对）

【每个 Task 都要做】
1. 先写失败测试（TDD），确认红灯原因正确；
2. 再写最小实现，跑该区域测试转绿；
3. 跑全量 Vitest + 全量 E2E；
4. 截图对比（涉及视觉的 Task）；
5. 回写计划 - [ ] 为 - [x]；
6. git add <具体文件>（禁止 git add . / -A）；
7. git commit，格式：<type>(scope): TaskN <简述>（pytest N passed）。

【关键约束（违反会返工）】
- docx 与 Markdown 编辑只改前端；Markdown 插图只新增 3 个文档图片接口，
  不改数据库表结构、不改权限模型、不改上传白名单。
- 不动 data-test / aria-label / 按钮文案 / 页面标题。
- 所有颜色走 CSS 变量；组件内禁止硬编码主题色。
- 常规表面禁止 backdrop-filter。
- 正文对比度 ≥ 4.5:1；焦点环 2px accent + 2px offset；点击目标 ≥ 44px。
- 动效 160–240ms，prefers-reduced-motion: reduce 下关闭。
- 断网可用：Vditor 运行时资源不得依赖 CDN。

【必须提前避开的坑（计划里已写明，别重新踩）】
1. Vditor 默认从 unpkg 拉 lute.min.js/i18n/图标，断网白屏 →
   构建前复制到 frontend/public/assets/vditor/dist，初始化 cdn: '/assets/vditor'。
2. 不能放 public/vditor/：后端只注册了 /assets 静态路由，会返回 index.html 白屏。
3. Vditor getValue() 会在文末补 \n → 必须 normalizeMarkdown() 后再比较，
   否则"没改却提示未保存"。
4. Playwright fill() 对 contenteditable 直接报错 →
   E2E 改「click + Ctrl+A + Backspace + type」。
5. docx-preview 不产出 <h1>，标题是带样式的 <p> →
   E2E 断言文本与表格数量，不要断言 h1。
6. 图片不能内嵌 base64：content_text 是 TEXT(64KB)。
7. <img> 不会带 Authorization 头 → 图片必须走短时效签名 URL，
   校验 exp + HMAC(sig)，用 hmac.compare_digest。
8. Vditor 工具栏注入大量中文 aria-label，可能与 phase14 的 getByRole 撞名 →
   收窄到 [data-test="md-editor"] 作用域，不改已有断言文案。

【完成汇报】
逐 Task 报告：改动文件、pytest/Vitest/E2E 数字、截图位置、
有没有偏离规格、以及新增图片接口的签名与鉴权说明。
最后给出 build 结果与阶段十七验收结论。

现在开始：先读上述文件，然后从 Task1 与 Task3 并行开始。
```
