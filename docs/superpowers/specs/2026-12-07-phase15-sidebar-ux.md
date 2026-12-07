# 阶段十五 左侧分类树体验重构 规格

- 日期：2026-12-07
- 归属：阶段十五（前端体验深度优化）
- 状态：**待评审**
- 前置：阶段十四完成，tag `v0.14-phase14`；基线 pytest 458 / Vitest 83 / E2E 47
- 触发原因：用户实测左侧分类树无法区分「库表 / Markdown / 图片 / Excel / Word」，
  且权限徽章每行重复形成噪音；展开态无键盘可达性

---

## 一、问题核对（已实读代码，2026-12-07）

| 编号 | 现象 | 根因（file:line） |
| --- | --- | --- |
| S15-01 | 展开态每一行长得一样，看不出类型 | `TreeNode.vue:23-46` 的类型图标只在 `collapsed` 分支渲染；展开态是 `v-else-if="!collapsed"` 的空 `<span class="w-4">` 占位，**完全不画图标** |
| S15-02 | 每行都挂「可管理」，把类型信息淹没 | `TreeNode.vue:81-85` 无条件渲染 `PermissionBadge`（只要有 permission） |
| S15-03 | 展开态无法用键盘进入 | `TreeNode.vue:4-13` 展开态是 `<div @click>`，`role` / `tabindex` 只在 `collapsed` 时设置 |
| S15-04 | 深层级难辨认归属 | `TreeNode.vue:9` 仅用 `paddingLeft = depth*12+8` 缩进，无层级引导线 |
| S15-05 | 节点多时只能靠滚动找 | `SideTree.vue:55-63` 无搜索/筛选 |
| S15-06 | 折叠图标栏的类型不可区分（仅 3 类） | `TreeNode.vue:41-78` 只分 category/table/document，文档内部不区分 md/png/xlsx/docx |

**已有数据基础（无需改后端）**：阶段十四 Task3 已让 `/tree` 返回
`extension` / `file_kind` / `field_count` / `row_count` / `child_count`，
`TreeNode` 直接消费即可。

---

## 二、设计方向（frontend-design）

- **目的**：在 280px 宽的侧栏里，让用户**不点开**就能判断「这是什么、有多少内容、我能不能改」。
- **调性**：工业实用（Industrial / utilitarian），延续 Arctic Glass：蓝白玻璃外壳 + 发丝线 +
  等宽数字。不引入新字体、不做彩色卡片化。
- **记忆点**：**类型字形 + 文本徽章双编码**——图标形状与 `MD`/`PDF`/`XLS`/`DOC`/`IMG` 文本
  同时出现，色盲用户也能读。
- **约束**：
  - 颜色只做辅助，**禁止仅用颜色表达类型**；
  - 正文对比度 ≥ 4.5:1，类型徽章 ≥ 4.5:1；
  - 行高 40px，移动端点击目标 ≥ 44px；
  - 动效 ≤ 200ms，`prefers-reduced-motion: reduce` 下关闭；
  - 复用 `--accent` / `--ink-*` / `--line-*` / `--radius-*` / `--space-*`，不新增主题变量。

### 类型编码表（图标形状 + 文本徽章 + 辅助色）

| 类型 | 图标 | 文本徽章 | 辅助色（仅辅助） |
| --- | --- | --- | --- |
| 分类 | 文件夹 | 靠形状识别 | teal `#0f8f83` |
| 资料表（库表） | 数据网格 | `库表` | accent 蓝 `#2f7cf6` |
| Markdown | 文档 + 折角 | `MD` | ink-soft |
| 纯文本 | 文档 + 折角 | `TXT` | ink-soft |
| Word | 文档 + 折角 | `DOC` | 蓝灰 `#2b5fa8` |
| PDF | 文档 + 折角 | `PDF` | 玫红 `#b4325a` |
| Excel/CSV | 数据网格 + 折角 | `XLS` | 绿 `#0f7d5c` |
| 图片 | 山景相框 | `IMG` | 紫 `#6b5bd2` |
| PPT | 演示框 | `PPT` | 橙 `#b45309` |
| 压缩包/其它 | 压缩盒 | `ZIP` / `FILE` | amber `#96650a` |

> 颜色值仅用于图标与徽章描边，不作为唯一识别手段；徽章文本始终可见。

---

## 三、行为契约

### S15-01 展开态类型识别（P1）

1. 展开态每行结构固定为：
   `[展开箭头 16px] [类型图标 16px] [名称 flex-1 truncate] [类型徽章] [权限（按规则）]`
2. 类型图标与徽章由 `node_type` + `extension` + `file_kind` 推导，抽成
   `frontend/src/utils/nodeType.js` 的 `nodeTypeMeta(node)`：
   - 返回 `{ key, label, badge, icon, tone }`；
   - 未知扩展名回退 `FILE`，不得抛错；
   - 分类返回 `child_count`，表返回 `field_count`/`row_count`，文档返回 `extension`。
3. 徽章宽度固定，避免名称长短导致行内跳动；名称超长省略且保留 `title`。

**验收**：E2E 在同一分类下放 `说明.md`、`制度.pdf`、`台账.xlsx`、`报告.docx`、`照片.png`
与一张资料表，侧栏可直接读到 `MD`/`PDF`/`XLS`/`DOC`/`IMG`/`库表` 六种徽章。

### S15-02 权限徽章降噪（P1）

1. 权限徽章显示规则：
   - `restricted` → 始终显示「受限」；
   - `permission` 为 `view` / `edit` → 始终显示（这是用户需要知道的可操作边界）；
   - `permission === 'manage'` → **默认隐藏**，仅在 `hover` / `focus-visible` / 当前激活行显示。
2. 隐藏时行内空间让给名称与类型徽章；不得用 `visibility:hidden` 造成布局跳动，
   统一用固定宽度的占位槽。

**验收**：Vitest 断言 manage 行默认不渲染徽章文本、hover 后出现；view 行始终可见。

### S15-03 树的无障碍与键盘（P1）

1. 容器 `role="tree"`，行 `role="treeitem"`，带 `aria-level`、`aria-selected`；
   分类节点带 `aria-expanded`。
2. 键盘：
   - `↑` / `↓` 在同级可见节点间移动焦点；
   - `→` 展开分类 / 进入首个子节点，`←` 收起 / 回到父节点；
   - `Enter` / `Space` 打开节点；
   - `Home` / `End` 跳到首/末节点。
3. 焦点态用 `:focus-visible` 2px accent 描边 + 2px 偏移，不依赖背景色。
4. 展开态行最小高度 40px，移动端（<1024px）≥ 44px。

**验收**：E2E 用键盘完成「展开分类 → 下移 → 打开文档」，全程不点鼠标；
`document.activeElement` 始终是 `[role="treeitem"]`。

### S15-04 层级引导与当前路径（P2）

1. 每个深度绘制 1px 垂直引导线（`--line`），最后一层用 `└` 短横线收尾；
   引导线随 hover 提升到 `--line-strong`。
2. 当前节点（`activeId`）除背景外，左侧加 2px accent 竖条；
   其祖先分类自动展开（仅本次会话，不写 localStorage）。
3. 深度 ≥ 4 时缩进步长从 12px 降到 8px，避免名称被挤没。

**验收**：E2E 几何量断言深度 3 的引导线存在；激活节点左竖条宽度 2px。

### S15-05 侧栏快速筛选（P2）

1. 侧栏头部下方增加筛选输入（`data-test="tree-filter"`），占位「筛选名称或类型」。
2. 匹配规则：名称包含关键词（不区分大小写）**或** 类型徽章匹配
   （如输入 `pdf`、`表`、`图片`）。
3. 命中节点的祖先链自动展开并高亮；未命中的兄弟节点隐藏。
4. 无命中时显示「没有匹配的内容」+「清除筛选」按钮。
5. 纯前端过滤，不发请求；`Esc` 清空并还焦点到输入框。

**验收**：E2E 输入 `pdf` 只留下 PDF 文档与其祖先分类；清除后恢复全量。

### S15-06 折叠图标栏（P2）

1. 折叠态使用与展开态**同一套** `nodeTypeMeta` 图标与颜色，不再只有 3 类。
2. 折叠态 tooltip 文案改为 `名称 · 类型`（如 `制度.pdf · PDF`）。

**验收**：Vitest 断言折叠态文档节点渲染 PDF 图标类；tooltip 含类型。

---

## 四、验收判据

| 编号 | 判据 | 验证方式 |
| --- | --- | --- |
| S15-01 | 侧栏可直接分辨 6 种类型 | E2E + 截图 |
| S15-02 | manage 徽章不常驻，view 徽章常驻 | Vitest |
| S15-03 | 全键盘可完成浏览与打开 | E2E |
| S15-04 | 引导线与激活竖条可见 | E2E 几何量 |
| S15-05 | 按名称/类型筛选生效 | E2E |
| S15-06 | 折叠态类型可辨、tooltip 含类型 | Vitest |

---

## 五、数据变更

**无。** 不改后端、不改数据库、不新增接口字段（复用阶段十四的 `node_display_meta`）。

---

## 六、风险与对策

| 风险 | 对策 |
| --- | --- |
| 侧栏过密导致可读性下降 | 徽章固定宽 34px、名称单行省略、计数只在 hover 出现 |
| 键盘导航与浏览器滚动冲突 | `ArrowUp/Down` 只移动焦点并 `preventDefault`，滚动交给 `scrollIntoView({block:'nearest'})` |
| 筛选破坏层级语义 | 只隐藏不删除 DOM，祖先链保留并标注「含匹配项」 |
| 颜色对比不足 | 徽章统一深色文字 + 浅底 + 描边，实测 ≥ 4.5:1 |
| 现有 E2E 依赖 `.side-tree` 文本点击 | 保留 `.side-tree` 容器与节点名称文本，不改可点击语义 |

---

## 七、开放问题

1. 类型徽章文案用 `XLS` 还是 `Excel`？本规格取 `XLS`（3 字符，等宽对齐）。
2. 是否需要「按类型过滤」的独立下拉？本规格只做关键词匹配（输入 `pdf`/`表`），
   避免侧栏再增加一个控件。
