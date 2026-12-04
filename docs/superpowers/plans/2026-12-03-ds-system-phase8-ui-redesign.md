# DS-System 知识库 第八阶段实施计划：前端体验重构（Arctic Glass）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在不改后端接口的前提下，把现有模板感界面重构为“现代轻快、蓝白渐变、毛玻璃”的冰川玻璃（Arctic Glass）体验：统一字体、色彩、层次、动效与状态，覆盖登录、分类、表格、文档、管理、回收站与搜索全部主链路。

**Architecture:** 先建立设计令牌与氛围层，再重做应用外壳，最后逐页替换。所有页面共用 `AppToaster / ConfirmDialog / PromptDialog / SkeletonBlock / GlassPanel / PageHeader / SegmentedControl` 等基础组件，禁止页面内硬编码颜色、圆角、阴影与动效时长。

**Tech Stack:** Vue 3.5、Vite 7、Pinia 3、Tailwind CSS 3.4、`@fontsource/manrope`、`@fontsource/noto-sans-sc`、`@fontsource/jetbrains-mono`、Vitest、Playwright。

**Spec:** `docs/superpowers/specs/2026-12-02-ds-system-knowledge-base-design.md`

**前置计划:** 第七阶段（稳定化与契约硬化）全部完成

## 设计方向（开工前锁定）

**Purpose（目的）：** 50 人以内私有知识库，信息密度不低，但需要长期使用不疲劳；第一眼要“轻、透、现代”，而不是“后台模板”。

**Tone（调性）：** 现代轻快的冰川玻璃（Arctic Glass）。只做这一个方向，不混入极繁、复古或玩趣。

**记忆点（Differentiation）：** “悬浮在冰蓝雾面中的资料层”——背景是缓慢流动的蓝白径向光雾，内容以半透明玻璃面板悬浮其上，所有面板边缘有一道 1px 冰晶高光；唯一强调色是电光蓝，青色只做边缘光，不抢主色。

**字体：**

| 用途 | 字体 | 说明 |
| --- | --- | --- |
| 拉丁展示 / 数字 / 标题 | Manrope | 几何但有人情味，避免 Inter / system-ui |
| 中文正文 | Noto Sans SC | 行高 ≥ 1.7，字距 0.02em |
| 数据 / 代码 / 版本号 | JetBrains Mono | `tabular-nums`，只用于数字与代码 |

**色彩：**

| 令牌 | 值 | 用途 |
| --- | --- | --- |
| `--bg-base` | `#F2F8FF` | 页面底色 |
| `--bg-ice` | `#E4F1FF` | 冰蓝光雾 |
| `--bg-warm` | `#FFFFFF` | 内容核心区 |
| `--ink` | `#0B1B33` | 主文字 |
| `--ink-soft` | `#5B7290` | 次要文字 |
| `--accent` | `#2F7CF6` | 唯一强调色 |
| `--edge` | `#38D6C4` | 冰晶边缘光，仅 10% 以内 |
| `--glass` | `rgba(255,255,255,0.68)` | 玻璃面板 |
| `--glass-border` | `rgba(255,255,255,0.78)` | 玻璃高光边 |
| `--danger` | `#E5484D` | 危险操作 |

**明确禁止：**

- 不做“白底 + 一条从上到下的蓝色线性渐变”的模板背景；背景必须是 2–3 层径向光雾 + 低透明噪点。
- 不用 `Inter`、`Roboto`、`Arial`、`system-ui` 作为展示字。
- 不用完全相同圆角、阴影、居中图标的卡片阵列。
- 不在正文上叠 `backdrop-filter`；玻璃只用于外壳、工具栏、抽屉与浮层，保证可读性。
- 不用纯黑 `#000` 与纯白 `#FFF` 做正文对比。
- 单屏只保留一个强调色；青色只能出现在边缘光、进度与选中态。
- **不写解释性文案**：不出现“请填写以下信息”“请登录您的账户”“用于演示”“方便你……”这类旁白；标题即说明。
- **不重复已知信息**：标签、占位符、按钮不重复表达同一件事；占位符只给格式示例，不给指令。
- **信息密度优先做减法**：一屏只保留一个主任务；辅助说明默认删除，只在出错、危险操作或不可逆操作时出现。
- **不用 emoji 当图标**：树节点、按钮、状态一律用 SVG 或文字符号，emoji 只允许出现在用户内容里。

**动效基准：**

- 页面入场：3–6 组，错峰 60–120ms；
- 微交互：150–200ms；
- 面板/抽屉：320–400ms；
- 场景切换：600–800ms；
- 缓动：`cubic-bezier(0.16, 1, 0.3, 1)`；
- 全部动效必须在 `prefers-reduced-motion: reduce` 下关闭。

## Global Constraints

- 只改前端，不改后端接口路径与返回结构；发现接口问题回到阶段七计划处理。
- 所有命令在 `frontend` 目录执行；依赖用 `npm install`。
- 每个 Task 结束必须 `npm run build` 通过，并在 Chrome 里截图自检。
- 所有颜色、字阶、间距、圆角、阴影、动效时长必须来自 CSS 变量；组件内禁止硬编码。
- 正文对比度 ≥ 4.5:1；按钮与焦点态 ≥ 3:1；可点击目标 ≥ 44×44px。
- 中文文案；空状态、错误态、加载态、禁用态必须齐全。
- 文案纪律：标题 ≤ 12 字，按钮 ≤ 6 字，表单标签 ≤ 6 字；禁止形容词堆砌与营销话术。
- 信息密度：登录/注册/改密页每屏表单字段 ≤ 3 个；页面头部操作按钮 ≤ 3 个，超出收进“更多”。
- 不引入大型 UI 框架；基础组件自建，保持体积可控。
- 每个 Task 通过后回写复选框并分两次提交（代码、计划）。

---

## 文件结构（第八阶段）

```text
frontend/src/
├── styles/
│   ├── tokens.css             # 颜色/字阶/间距/圆角/阴影/动效
│   ├── glass.css              # 玻璃面板、边缘光、噪点
│   └── motion.css             # 入场编排、悬停、降级
├── components/
│   ├── AtmosphereBackdrop.vue # 蓝白径向光雾 + 噪点
│   ├── GlassPanel.vue
│   ├── PageHeader.vue
│   ├── SegmentedControl.vue
│   ├── SkeletonBlock.vue
│   ├── AppToaster.vue
│   ├── ConfirmDialog.vue
│   ├── PromptDialog.vue
│   └── EmptyState.vue         # 重做
├── layouts/AppLayout.vue      # 重做
├── components/TopBar.vue      # 重做
├── components/SideTree.vue    # 重做
├── components/TreeNode.vue    # 重做
├── views/
│   ├── LoginView.vue
│   ├── RegisterView.vue
│   ├── ChangePasswordView.vue
│   ├── CategoryView.vue
│   ├── TableView.vue
│   ├── TableDesigner.vue
│   ├── DocumentView.vue
│   ├── SearchView.vue
│   ├── RecycleBinView.vue
│   ├── AuditLogView.vue
│   ├── AdminUsersView.vue
│   ├── AdminGroupsView.vue
│   └── NotificationsView.vue
└── style.css                  # 只保留入口与基础 reset
```

---

### Task 1: 设计令牌、字体与氛围层

**Files:**
- Create: `frontend/src/styles/tokens.css`
- Create: `frontend/src/styles/glass.css`
- Create: `frontend/src/styles/motion.css`
- Create: `frontend/src/components/AtmosphereBackdrop.vue`
- Modify: `frontend/src/style.css`
- Modify: `frontend/tailwind.config.js`
- Modify: `frontend/src/App.vue`
- Modify: `frontend/package.json`

- [x] **Step 1: 安装字体**

```powershell
cd frontend
npm install @fontsource/manrope @fontsource/noto-sans-sc @fontsource/jetbrains-mono
```

- [x] **Step 2: 写设计令牌**

`tokens.css` 至少包含：

```css
:root {
  --bg-base: #f2f8ff;
  --bg-ice: #e4f1ff;
  --bg-warm: #ffffff;
  --ink: #0b1b33;
  --ink-soft: #5b7290;
  --accent: #2f7cf6;
  --accent-strong: #1f62d6;
  --edge: #38d6c4;
  --danger: #e5484d;
  --glass: rgba(255, 255, 255, 0.68);
  --glass-strong: rgba(255, 255, 255, 0.84);
  --glass-border: rgba(255, 255, 255, 0.78);
  --line: rgba(11, 27, 51, 0.08);

  --font-display: 'Manrope', 'Noto Sans SC', sans-serif;
  --font-body: 'Noto Sans SC', 'Manrope', sans-serif;
  --font-mono: 'JetBrains Mono', monospace;

  --text-xs: 12px;
  --text-sm: 13px;
  --text-base: 15px;
  --text-lg: 18px;
  --text-xl: 24px;
  --text-2xl: 32px;
  --text-3xl: 44px;

  --radius-sm: 8px;
  --radius-md: 14px;
  --radius-lg: 22px;
  --radius-pill: 999px;

  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 24px;
  --space-6: 32px;
  --space-7: 48px;
  --space-8: 64px;

  --shadow-1: 0 2px 8px rgba(31, 98, 214, 0.06);
  --shadow-2: 0 8px 28px rgba(31, 98, 214, 0.10);
  --shadow-3: 0 24px 64px rgba(11, 27, 51, 0.16);

  --ease-out: cubic-bezier(0.16, 1, 0.3, 1);
  --dur-fast: 160ms;
  --dur-base: 320ms;
  --dur-slow: 640ms;
}
```

- [x] **Step 3: 写玻璃与氛围层**

`glass.css`：

- `.glass-panel`：`background: var(--glass)` + `backdrop-filter: blur(18px) saturate(140%)` + 1px 高光边 + 内阴影；
- `.glass-panel--strong`：用于顶栏与抽屉；
- `.edge-light`：`::after` 画 1px 青蓝渐变边缘光，只用于选中/悬停；
- 正文区域禁止使用玻璃类。

`AtmosphereBackdrop.vue`：

- 固定层，`z-index: 0`；
- 三层径向渐变：左上冰蓝、右下淡青、中心暖白；
- 叠 3–5% 噪点（SVG `feTurbulence` data-URI）；
- 提供 `subtle` 与 `vivid` 两种强度，登录页用 `vivid`，内页用 `subtle`。

- [x] **Step 4: 配置 Tailwind 与字体入口**

- `tailwind.config.js` 的 `fontFamily` 改为 `display / body / mono` 三组；
- 移除 `Inter` 与默认蓝 `primary` 色板，改为 `ink / accent / edge / glass` 语义色；
- `style.css` 只保留 reset、字体 import、body 背景与滚动条。

- [x] **Step 5: 验证**

```powershell
cd frontend
npm run build
```

在 Chrome 打开任一页面，确认：

- 背景是光雾，不是线性渐变条；
- 正文没有玻璃模糊；
- 字体不是 Inter/system-ui。

- [x] **Step 6: 提交**

```powershell
git add frontend/src/styles frontend/src/components/AtmosphereBackdrop.vue frontend/src/style.css frontend/tailwind.config.js frontend/src/App.vue frontend/package.json frontend/package-lock.json
git commit -m "feat(frontend): 阶段八 Task1 建立 Arctic Glass 设计令牌"
```

---

### Task 2: 应用外壳重构

**Files:**
- Modify: `frontend/src/layouts/AppLayout.vue`
- Modify: `frontend/src/components/TopBar.vue`
- Modify: `frontend/src/components/SideTree.vue`
- Modify: `frontend/src/components/TreeNode.vue`
- Create: `frontend/src/components/Breadcrumb.vue`
- Modify: `frontend/src/App.vue`

- [x] **Step 1: 重做顶栏**

要求：

- 高 64px，`glass-panel--strong`；
- 左侧品牌字用 `Manrope 700`，字距 `-0.03em`；
- 中间搜索框为玻璃胶囊，聚焦时边缘光；
- 通知铃铛、用户菜单统一 44px 点击区；
- 用户菜单改为可键盘操作的弹层，不用 hover-only。

- [x] **Step 2: 重做侧栏**

要求：

- 宽 280px，玻璃面板，与内容区有 16px 间距，形成“悬浮”而非贴边；
- 分类树行高 40px，选中态用浅蓝底 + 左侧 3px 电光蓝；
- 受保护节点用青色小锁点，不用大图标；
- 支持折叠为 72px 图标栏；
- 移动端改为抽屉，遮罩可点击关闭。

- [x] **Step 3: 增加面包屑**

`Breadcrumb.vue` 显示“全部资料 / 示例知识库 / 制度与规范”，最后一级加粗；移动端只显示最后两级。

- [x] **Step 4: 验证**

```powershell
cd frontend
npm run build
```

Chrome 截图检查 1440px 与 390px 两档。

- [x] **Step 5: 提交**

```powershell
git add frontend/src/layouts/AppLayout.vue frontend/src/components/TopBar.vue frontend/src/components/SideTree.vue frontend/src/components/TreeNode.vue frontend/src/components/Breadcrumb.vue frontend/src/App.vue
git commit -m "feat(frontend): 阶段八 Task2 重构应用外壳与分类树"
```

---

### Task 3: 登录、注册与修改密码

**Files:**
- Modify: `frontend/src/views/LoginView.vue`
- Modify: `frontend/src/views/RegisterView.vue`
- Modify: `frontend/src/views/ChangePasswordView.vue`

- [x] **Step 1: 登录页布局**

要求：

- 左右非对称：左侧 55% 为品牌与光雾，右侧 45% 为玻璃登录卡；
- 左侧大标题 56–72px，Manrope 700，字距 `-0.03em`；
- 品牌区放一句具体的产品说明，不写“赋能/新一代”；
- 右侧玻璃卡宽度 420px，输入框 48px 高；
- 错误提示用内联条 + toast，不弹原生 alert；
- 入场序列：标题 → 副标题 → 表单，错峰 80ms。

- [x] **Step 2: 注册与改密页**

- 与登录页同一套左右结构；
- 改密页显示密码强度条与规则清单；
- 成功后清理登录态并回登录页，toast 提示。

- [x] **Step 3: 验证**

```powershell
cd frontend
npm run build
```

Chrome 实测：登录、错误密码、注册、强制改密跳转。

- [x] **Step 4: 提交**

```powershell
git add frontend/src/views/LoginView.vue frontend/src/views/RegisterView.vue frontend/src/views/ChangePasswordView.vue
git commit -m "feat(frontend): 阶段八 Task3 重构登录注册与改密页"
```

---

### Task 4: 分类页与树交互

**Files:**
- Modify: `frontend/src/views/CategoryView.vue`
- Create: `frontend/src/components/ContentCard.vue`
- Modify: `frontend/src/components/EmptyState.vue`

- [x] **Step 1: 页面头部**

- 标题 32px + 分类路径；
- 右侧操作按钮分主次：主按钮“新建资料表”，次按钮“新建子分类 / 上传文档 / 授权”；
- 权限徽标用玻璃胶囊，不用绿色文字裸露。

- [x] **Step 2: 内容卡片**

- 分类、资料表、文档用同一 `ContentCard`，但类型色不同：分类冰蓝、表电光蓝、文档青色；
- 卡片左侧 40px 类型图标，右侧权限与更新时间；
- hover 时上浮 2px + 边缘光，不用大面积阴影；
- 空状态包含一句行动建议与主按钮。

- [x] **Step 3: 筛选与新建向导**

- 顶部用 `SegmentedControl`（全部 / 分类 / 表 / 文档）；
- 建表向导改为右侧抽屉，分“基本信息 / 字段设计 / 预览”三步；
- 字段行支持上移、下移、删除，选项字段用标签输入。

- [x] **Step 4: 验证**

```powershell
cd frontend
npm run build
```

Chrome 实测：进入分类、切换筛选、建表向导、受保护分类。

- [x] **Step 5: 提交**

```powershell
git add frontend/src/views/CategoryView.vue frontend/src/components/ContentCard.vue frontend/src/components/EmptyState.vue
git commit -m "feat(frontend): 阶段八 Task4 重构分类页与内容卡片"
```

---

### Task 5: 资料表页重构

**Files:**
- Modify: `frontend/src/views/TableView.vue`
- Modify: `frontend/src/views/TableDesigner.vue`
- Create: `frontend/src/components/DataTable.vue`
- Create: `frontend/src/components/RowDrawer.vue`

- [x] **Step 1: 工具栏**

- 吸顶玻璃工具栏：表名、行数、权限、搜索、筛选、导入、导出、新增行；
- 小屏折叠为“更多”菜单；
- 按钮统一 40px 高、12px 圆角。

- [x] **Step 2: 数据表**

- 表头吸顶、行高 48px、斑马纹用 2% 蓝；
- 数字列右对齐、`tabular-nums`；
- 空值显示“—”而不是空白；
- 加载中用 `SkeletonBlock`，错误态显示重试按钮；
- 行操作放右侧，hover 才显形。

- [x] **Step 3: 行编辑与冲突**

- 新增/编辑改为右侧 `RowDrawer`，字段分组、必填标记、即时校验；
- 409 冲突用玻璃 `ConfirmDialog`，提供“覆盖”与“重新加载”；
- 删除行用危险确认，文案说明不可恢复。

- [x] **Step 4: 表设计器**

- 左侧字段列表、右侧字段配置、顶部保存；
- 类型变更时显示“可能丢失精度”的提示；
- 保存成功后 toast，不弹 alert。

- [x] **Step 5: 验证**

```powershell
cd frontend
npm run build
```

Chrome 实测：4 行数据、筛选、编辑、冲突、导入导出入口。

- [x] **Step 6: 提交**

```powershell
git add frontend/src/views/TableView.vue frontend/src/views/TableDesigner.vue frontend/src/components/DataTable.vue frontend/src/components/RowDrawer.vue
git commit -m "feat(frontend): 阶段八 Task5 重构资料表页与行编辑"
```

---

### Task 6: 文档页重构

**Files:**
- Modify: `frontend/src/views/DocumentView.vue`
- Create: `frontend/src/components/VersionTimeline.vue`
- Create: `frontend/src/components/DocumentReader.vue`

- [x] **Step 1: 阅读布局**

- 左侧 70% 阅读区、右侧 30% 版本时间线；
- 阅读区最大宽度 78ch，行高 1.8；
- Markdown 文本直接编辑时切换为“编辑模式”，保存按钮固定底部；
- 预览图与 PDF 用玻璃容器包住，避免白底突兀。

- [x] **Step 2: 版本时间线**

- 当前版本高亮，历史版本按时间倒序；
- 每项显示版本号、时间、文件大小、抽取状态；
- 回滚操作用确认弹层，说明会生成新版本。

- [x] **Step 3: 验证**

```powershell
cd frontend
npm run build
```

Chrome 实测：打开文档、编辑保存、上传版本、回滚确认。

- [x] **Step 4: 提交**

```powershell
git add frontend/src/views/DocumentView.vue frontend/src/components/VersionTimeline.vue frontend/src/components/DocumentReader.vue
git commit -m "feat(frontend): 阶段八 Task6 重构文档阅读与版本页"
```

---

### Task 7: 管理页重构

**Files:**
- Modify: `frontend/src/views/AdminUsersView.vue`
- Modify: `frontend/src/views/AdminGroupsView.vue`
- Modify: `frontend/src/views/AuditLogView.vue`
- Modify: `frontend/src/views/RecycleBinView.vue`
- Modify: `frontend/src/views/NotificationsView.vue`
- Modify: `frontend/src/views/SearchView.vue`

- [x] **Step 1: 统一管理页骨架**

- `PageHeader` + 玻璃内容面板；
- 列表用 `DataTable` 的只读模式；
- 筛选器统一放左侧，主操作放右侧；
- 分页统一样式与每页条数选择。

- [x] **Step 2: 用户与用户组**

- 用户状态用彩色胶囊（待审核/正常/停用）；
- 重置密码用确认弹层，成功后 toast 显示临时密码；
- 用户组成员管理改为双栏穿梭框，不再用逗号分隔输入。

- [x] **Step 3: 审计与回收站**

- 审计日志支持动作、用户、时间范围筛选；
- 回收站显示批次卡片，恢复与彻底删除分级；
- 彻底删除必须输入名称 + 危险色确认。

- [x] **Step 4: 通知与搜索**

- 通知中心按未读/全部分组；
- 搜索结果分组展示，命中词高亮，空结果给出建议。

- [x] **Step 5: 验证**

```powershell
cd frontend
npm run build
```

Chrome 实测：用户、组、审计、回收站、通知、搜索各一页。

- [x] **Step 6: 提交**

```powershell
git add frontend/src/views/AdminUsersView.vue frontend/src/views/AdminGroupsView.vue frontend/src/views/AuditLogView.vue frontend/src/views/RecycleBinView.vue frontend/src/views/NotificationsView.vue frontend/src/views/SearchView.vue
git commit -m "feat(frontend): 阶段八 Task7 重构管理与搜索页面"
```

---

### Task 8: 动效与可访问性

**Files:**
- Modify: `frontend/src/styles/motion.css`
- Modify: 所有页面与基础组件

- [x] **Step 1: 入场编排**

- 每个页面最多 6 组入场；
- 顺序：页头 → 工具栏 → 内容卡片/表格 → 侧栏辅助信息；
- 只动 `opacity` 与 `translateY(16px)`；
- `prefers-reduced-motion: reduce` 下全部关闭。

- [x] **Step 2: 交互反馈**

- 按钮 hover 上浮 1px、active 下压 1px；
- 卡片 hover 边缘光扫过；
- 输入框 focus 有 2px 电光蓝外圈；
- 表格行 hover 用 3% 蓝底，不改变布局。

- [x] **Step 3: 可访问性**

- 所有图标按钮有 `aria-label`；
- 弹层焦点陷阱、ESC 关闭、关闭后焦点回到触发元素；
- 键盘可完成登录、搜索、建表、行编辑、确认弹层；
- 检查正文对比度 ≥ 4.5:1。

- [x] **Step 4: 验证**

```powershell
cd frontend
npm run test:unit
npm run build
```

Chrome 开启 reduced motion 模拟，确认无动画。

- [x] **Step 5: 提交**

```powershell
git add frontend/src/styles/motion.css
git add -u frontend/src
git commit -m "feat(frontend): 阶段八 Task8 编排动效并补齐可访问性"
```

---

### Task 9: 响应式适配

**Files:**
- Modify: `frontend/src/layouts/AppLayout.vue`
- Modify: 所有页面与基础组件

**断点：**

| 宽度 | 行为 |
| --- | --- |
| ≥ 1440px | 侧栏 280px，内容最大 1440px |
| 1024–1439px | 侧栏 240px，卡片两列 |
| 768–1023px | 侧栏折叠为 72px，表格横向滚动 |
| < 768px | 侧栏抽屉，登录页单列，工具栏折叠为更多菜单 |

- [ ] **Step 1: 实现四档断点**

- 使用 Tailwind `sm/md/lg/xl` 与少量容器查询；
- 表格在窄屏保留横向滚动，不压扁列；
- 抽屉宽度不超过 `min(92vw, 480px)`。

- [ ] **Step 2: 验证**

Chrome DevTools 依次检查 1440 / 1024 / 768 / 390 四档，截图留档。

```powershell
cd frontend
npm run build
```

- [ ] **Step 3: 提交**

```powershell
git add -u frontend/src
git commit -m "feat(frontend): 阶段八 Task9 完成四档响应式适配"
```

---

### Task 10: 视觉 QA 与回归

**Files:**
- Modify: `frontend/e2e/smoke.spec.js`
- Create: `docs/superpowers/reviews/2026-12-03-phase8-visual-qa.md`

- [ ] **Step 1: 反 AI 味清单**

逐项检查：

| # | 检查项 | 通过标准 |
| --- | --- | --- |
| 1 | 展示字体 | Manrope / Noto Sans SC，无 Inter/system-ui |
| 2 | 配色 | 蓝白径向光雾 + 单一电光蓝，不是线性蓝渐变 |
| 3 | 布局 | 非对称外壳、悬浮侧栏，不是居中三卡 |
| 4 | 卡片 | 类型有区分，不是同一模板复制 |
| 5 | 状态 | 加载、空、错误、禁用、悬停、聚焦齐全 |
| 6 | 动效 | 有编排、有降级，不是全 300ms 淡入 |
| 7 | 层次 | 有光雾、噪点、玻璃高光，不是纯色平铺 |
| 8 | 可访问性 | 对比度、焦点圈、键盘操作全部通过 |

- [ ] **Step 2: 截图清单**

至少保留：

- 登录页；
- 分类页（含侧栏与内容卡）；
- 资料表页（含工具栏与行编辑）；
- 文档页（含版本时间线）；
- 回收站；
- 390px 移动端分类页。

- [ ] **Step 3: 回归**

```powershell
cd frontend
npm run test:unit
npm run test:e2e
npm run build
cd ..
.venv\Scripts\python.exe -m pytest -q
```

预期：单元测试、E2E、构建、后端全量全部通过。

- [ ] **Step 4: 提交**

```powershell
git add frontend/e2e/smoke.spec.js docs/superpowers/reviews/2026-12-03-phase8-visual-qa.md
git add -u frontend/src
git commit -m "feat(frontend): 阶段八 Task10 完成视觉验收与回归"
```

---

## 阶段八验收

- [ ] 登录、分类、表格、文档、管理、回收站、搜索全部使用新设计系统
- [ ] 蓝白径向光雾 + 毛玻璃外壳，不是模板线性渐变
- [ ] 字体为 Manrope + Noto Sans SC + JetBrains Mono
- [ ] 所有页面有加载、空、错误、禁用、悬停、聚焦状态
- [ ] 无原生 `window.alert/confirm/prompt`
- [ ] 1440 / 1024 / 768 / 390 四档截图通过
- [ ] 对比度与键盘操作通过
- [ ] Vitest、Playwright、`npm run build`、后端全量 pytest 全部通过
- [ ] 打 tag：`v0.8-phase8`

---

## 自查：阶段八覆盖的体验问题

| 当前问题 | 对应任务 |
| --- | --- |
| system-ui + Inter 模板感 | Task 1 |
| 平铺白底、无层次 | Task 1 |
| 顶栏/侧栏贴边、无悬浮感 | Task 2 |
| 登录页普通卡片 | Task 3 |
| 分类页信息层级弱 | Task 4 |
| 表格页无骨架屏、工具栏散乱 | Task 5 |
| 文档页阅读体验差 | Task 6 |
| 管理页原生弹窗与逗号输入 | Task 7 |
| 无动效编排、无 reduced motion | Task 8 |
| 移动端未验证 | Task 9 |
| 无视觉验收标准 | Task 10 |
