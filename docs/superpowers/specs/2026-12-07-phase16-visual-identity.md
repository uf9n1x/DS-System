# 阶段十六 前端视觉体系重构（Archive 档案馆）规格

- 日期：2026-12-07
- 归属：阶段十六（视觉识别系统 v2）
- 状态：**待评审**
- 前置：阶段十四完成，tag `v0.14-phase14`；阶段十五交互规格已提交（`2026-12-07-phase15-sidebar-ux.md`）
- 取代关系：本文**取代阶段十五中的颜色/字体/圆角/阴影部分**；阶段十五的类型识别、
  权限降噪、键盘导航、层级引导、快速筛选等**交互契约继续有效**，作为本阶段 Task3/8 的一部分执行

---

## 一、为什么改

当前视觉是「蓝白玻璃」：蓝色径向光雾、`backdrop-filter` 玻璃面板、蓝渐变 Logo、
统一大圆角卡片、蓝色投影。问题不是不好看，而是**没有身份**：

- 任意 SaaS 换个 Logo 就能变成同一套界面，缺少记忆点；
- 全局玻璃模糊削弱了文字对比与层级，长时间阅读文档容易疲劳；
- 蓝色同时承担品牌、链接、主按钮、选中态、焦点环五种语义，强调失效；
- 卡片圆角与投影过于统一，信息密度被“卡片感”稀释。

新方向：**档案馆（Archive）**——把产品做成一张安静的阅览桌：暖纸、墨字、朱砂印记、
发丝分隔线、衬线标题。它与「内网资料统一归档」的产品语义一致，也天然适合长时间阅读。

---

## 二、设计方向（frontend-design）

- **目的**：让资料库看起来像一间可信赖的档案馆，而不是一个通用后台模板。
- **调性**：杂志编辑（Editorial）+ 工业实用（Industrial）的克制混合——
  衬线大标题负责气质，等宽数字与发丝线负责精度；**只选这一个方向，不混搭**。
- **记忆点**：**暖纸 + 朱砂**。用户离开后应该记得“那个米色纸感、红色印章式强调的资料库”。
- **约束**：
  - 不引入第二强调色；朱砂只用于主操作、当前选中、焦点环与关键数字；
  - 正文对比度 ≥ 4.5:1，大标题 ≥ 3:1，控件边界 ≥ 3:1；
  - 点击目标 ≥ 44×44px（桌面密集表格可 36px 行高，但操作按钮命中区补足）；
  - 动效 160–240ms，`prefers-reduced-motion: reduce` 下全部关闭；
  - 不使用 `backdrop-filter` 作为常规表面（仅允许在浮层遮罩上使用一次）。

---

## 三、设计令牌（必须逐项落地）

### 3.1 颜色

写入 `frontend/src/styles/tokens.css`，组件内禁止硬编码色值。

| 令牌 | 值 | 用途 |
| --- | --- | --- |
| `--paper` | `#F4F0E8` | 页面底色（暖纸） |
| `--paper-raised` | `#FBF8F1` | 卡片、输入框、浮层表面 |
| `--paper-sunken` | `#EDE7DB` | 表头、代码块、次级区域 |
| `--ink` | `#1C1917` | 主文字（暖近黑，禁止纯黑） |
| `--ink-soft` | `#57504A` | 次级文字 |
| `--ink-faint` | `#8A8177` | 辅助文字、占位符 |
| `--rule` | `rgba(28, 25, 23, 0.10)` | 发丝分隔线 |
| `--rule-strong` | `rgba(28, 25, 23, 0.18)` | 输入框/按钮边界 |
| `--accent` | `#9C3B2E` | 朱砂：主按钮、选中、焦点 |
| `--accent-strong` | `#7C2B21` | hover/active |
| `--accent-soft` | `rgba(156, 59, 46, 0.08)` | 选中底、轻提示底 |
| `--success` | `#2E6B4F` | 成功 |
| `--warning` | `#94651C` | 警告 |
| `--danger` | `#A32B2B` | 危险/删除 |
| `--info` | `#33587A` | 信息 |

**类型辅助色（仅用于图标描边与 2px 左标，不用于文字）**：

| 类型 | 值 |
| --- | --- |
| 分类 | `#2E6B4F` |
| 资料表 | `#33587A` |
| Markdown / 纯文本 | `#57504A` |
| PDF | `#9C3B2E` |
| Word | `#2F4F7A` |
| Excel / CSV | `#2E6B4F` |
| 图片 | `#6B4E7A` |
| PPT | `#94651C` |
| 压缩包 / 其它 | `#7A5A1E` |

> 类型识别不得只靠颜色：图标形状 + 文本徽章（`MD`/`PDF`/`XLS`/`DOC`/`IMG`/`库表`）必须同时存在。

### 3.2 字体

| 角色 | 字体 | 说明 |
| --- | --- | --- |
| 展示字（中） | `Noto Serif SC` | 新增依赖 `@fontsource/noto-serif-sc`，字重 600/700 |
| 展示字（拉丁） | `Source Serif 4` | 新增依赖 `@fontsource/source-serif-4`，字重 600 |
| 正文 | `Noto Sans SC` + `Manrope` | 已有依赖，不新增 |
| 等宽 | `JetBrains Mono` | 已有依赖 |

字阶：

| 令牌 | 值 | 用途 |
| --- | --- | --- |
| `--text-2xs` | `11px` | 徽章、表头、元信息 |
| `--text-xs` | `12px` | 辅助文字 |
| `--text-sm` | `13px` | 表格、侧栏 |
| `--text-base` | `15px` | 正文 |
| `--text-lg` | `17px` | 小标题 |
| `--text-xl` | `22px` | 页面副标题 |
| `--text-2xl` | `30px` | 页面主标题 |
| `--text-3xl` | `44px` | 登录/空态大标题 |
| `--text-4xl` | `60px` | 品牌页 |

排版规则：

- 大标题用衬线，`font-weight: 600`，`letter-spacing: -0.01em`，`line-height: 1.15`；
- 中文正文 `line-height: 1.75`，`letter-spacing: 0.01em`；
- 文档正文（Markdown）用 `Noto Serif SC` 16.5px / 1.9，最大行宽 `68ch`；
- 数字一律 `JetBrains Mono` + `font-variant-numeric: tabular-nums`。

### 3.3 形状、阴影、间距

| 令牌 | 值 |
| --- | --- |
| `--radius-xs` | `3px` |
| `--radius-sm` | `6px` |
| `--radius-md` | `10px` |
| `--radius-lg` | `14px` |
| `--shadow-1` | `0 1px 2px rgba(28,25,23,0.06)` |
| `--shadow-2` | `0 8px 24px rgba(28,25,23,0.10)` |
| `--shadow-3` | `0 24px 64px rgba(28,25,23,0.18)` |

- 常规表面**不加阴影**，只用 1px `--rule` 边界；
- 阴影只用于下拉菜单、抽屉、对话框；
- 间距沿用 4px 基准（4/8/12/16/24/32/48/64）。

### 3.4 背景

- 移除 `AtmosphereBackdrop` 的蓝/青光雾与 `backdrop-filter`；
- 改为：`--paper` 底 + 一层极淡暖色径向渐变（左上，`rgba(156,59,46,0.05)`）+ 2.5% 噪点；
- 允许一条 1px 水平发丝线作为页面顶部装饰，不做渐变光带。

### 3.5 动效

| 场景 | 时长 | 缓动 |
| --- | --- | --- |
| hover / 按压 | 160ms | `ease-out` |
| 菜单 / 面板 | 240ms | `cubic-bezier(0.16, 1, 0.3, 1)` |
| 抽屉 / 对话框 | 320ms | 同上 |

- 只动 `opacity` 与 `transform`；
- `prefers-reduced-motion: reduce` 下时长归零。

---

## 四、组件规范

### 4.1 外壳

- 顶栏：`--paper` 95% 不透明 + 1px 底部 `--rule`，高 60px，无圆角、无玻璃；
- 侧栏：`--paper` 底 + 右侧 1px `--rule`，宽 300px（1024–1439 为 260px），无圆角；
- 内容区：最大宽 1280px，左右留白 32–40px；
- 面包屑：`12px` 等宽分隔符 `/`，当前项用 `--ink` + 衬线 600。

### 4.2 按钮

| 类型 | 规则 |
| --- | --- |
| 主按钮 | `--accent` 底 + `--paper-raised` 文字，`--radius-sm`，高 40px，无发光阴影 |
| 次按钮 | 透明底 + 1px `--rule-strong` + `--ink` 文字 |
| 文字按钮 | 仅文字，hover 出现 `--accent-soft` 底 |
| 危险按钮 | `--danger` 文字 + 透明底，hover 才填充 8% |

禁止：蓝色渐变、彩色投影、`rounded-full` 主按钮。

### 4.3 输入

- 表面 `--paper-raised`，1px `--rule`，`--radius-sm`，高 40px；
- focus：边框变 `--accent` + 3px `--accent-soft` 外环；
- 搜索框不再用胶囊形，改 10px 圆角矩形。

### 4.4 卡片与列表

- 资料卡片改为「索引条目」：左侧 2px 类型色竖条 + 1px `--rule` 边框 + `--paper-raised` 底，
  **无阴影**，hover 只加深边框与竖条；
- 条目内：名称（15px 500）+ 元信息（11px mono）+ 类型徽章；
- 分类页不再使用统一大圆角卡片网格，改为 1 列/2 列索引列表（≥1280px 可 2 列）。

### 4.5 表格

- 表头 `--paper-sunken` + 11px mono 大写 + 字距 0.08em；
- 行高 44px，1px `--rule` 分隔，**去掉斑马纹**，hover 用 `--accent-soft` 40%；
- 首列与操作列 sticky 保留，sticky 单元格背景必须不透明；
- 数字右对齐、等宽。

### 4.6 浮层

- 对话框/抽屉：`--paper-raised` + 1px `--rule` + `--shadow-3` + 14px 圆角；
- toast：左下或右下，`--paper-raised` + 3px 左侧状态色条，无玻璃；
- 遮罩：`rgba(28,25,23,0.32)`，不使用 `backdrop-filter`。

### 4.7 文档阅读器

- 阅读区像一张纸：`--paper-raised`，1px `--rule`，内边距 40px；
- 正文衬线 16.5px / 1.9，最大 68ch；
- Markdown 的 h1/h2/h3 用衬线，代码块用 `--paper-sunken` + 1px `--rule`；
- 版本时间线在右侧，用 1px 竖线 + 圆点，当前版本用朱砂实心点。

### 4.8 登录页

- 左侧品牌区：暖纸底 + 60px 衬线大标题 + 一条 1px 朱砂短线；
- Logo 改为「墨色方框 + 衬线 DS」，去掉蓝渐变与发光；
- 右侧表单：`--paper-raised` 卡片，1px 边框，无玻璃模糊。

---

## 五、页面范围

| 页面/组件 | 必改点 |
| --- | --- |
| `AtmosphereBackdrop.vue` | 去光雾，改暖纸 + 噪点 |
| `TopBar.vue` / `AuthShell.vue` | 去玻璃、去渐变 Logo |
| `AppLayout.vue` / `SideTree.vue` / `TreeNode.vue` / `Breadcrumb.vue` | 纸面侧栏 + 类型体系 + 键盘/筛选（吸收阶段十五） |
| `CategoryView.vue` / `ContentCard.vue` | 索引条目化 |
| `TableView.vue` / `DataTable.vue` / `RowDrawer.vue` / `TableWizardDrawer.vue` | 表格与抽屉新表面 |
| `DocumentView.vue` / `DocumentReader.vue` / `VersionTimeline.vue` | 纸面阅读器 |
| `ConfirmDialog.vue` / `PromptDialog.vue` / `AppToaster.vue` | 新浮层规范 |
| `LoginView.vue` / `RegisterView.vue` / `ChangePasswordView.vue` | 新品牌构图 |
| 管理页/回收站/搜索/通知 | 统一表面、表格、空态 |

---

## 六、验收判据

| 编号 | 判据 | 验证方式 |
| --- | --- | --- |
| V16-01 | 全站无蓝色光雾、无常规玻璃、无蓝渐变 Logo | 代码检索 `backdrop-filter`/`#2f7cf6`/`from-[var(--accent)]` + 截图 |
| V16-02 | 新令牌逐项落地，组件无硬编码色值 | 检索 `#[0-9a-fA-F]{6}`（白名单除外） |
| V16-03 | 正文/次级文字/徽章对比度 ≥ 4.5:1 | 脚本计算 + 人工抽查 |
| V16-04 | 375 / 768 / 1440px 三档无溢出、无遮挡 | Playwright 截图 + 几何量 |
| V16-05 | 键盘焦点全站可见（2px accent + 2px offset） | E2E 抽查登录/侧栏/表格 |
| V16-06 | `prefers-reduced-motion` 下无动画 | 代码检索 + E2E emulateMedia |
| V16-07 | 现有 458 pytest / 83 Vitest / 47 E2E 不回归 | 全量回归 |

---

## 七、风险与对策

| 风险 | 对策 |
| --- | --- |
| 中文字体体积大 | 用 `@fontsource` 的 unicode-range 分包，`font-display: swap`；只引 600/700 |
| 暖纸底在低亮度屏幕发灰 | 提供 `--paper` 单点可调；正文仍用 `--ink` 保证对比 |
| 全站改色遗漏硬编码 | 先替换令牌，再逐组件替换；最后跑色值检索 |
| 视觉改动导致 E2E 选择器失效 | 只改类名内的样式，不改 `data-test`/`aria-label`/文案 |
| 一次性改太多难回退 | 按 Task 分 8 次提交，每个 Task 独立可回滚 |

---

## 八、明确不做

- 不做暗色主题（本阶段只做纸面亮色；令牌结构预留，后续可加）；
- 不改路由、权限、接口、数据库；
- 不做动效大片（保持工具感）；
- 不引入 UI 组件库。
