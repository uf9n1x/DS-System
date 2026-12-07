# 阶段十三规格评审报告

- 日期：2026-12-07
- 评审对象：`docs/superpowers/specs/2026-12-07-phase13-spec-gap-closure.md`
- 评审方式：逐条核对规格前提与现有代码（**只读，未改任何实现**）
- 结论：**有条件通过**，6 处必须修正、4 处建议补充、2 处事实错误

---

## 一、结论摘要

| 项 | 数量 | 说明 |
| --- | --- | --- |
| 事实错误（规格写错） | 2 | G3 上传入口形态、G1 拦截路径完整性 |
| 必须修正（会导致返工） | 6 | 见第二节 |
| 建议补充 | 4 | 见第三节 |
| 前提验证通过 | 5 | 见第四节 |

**核心判断：G1/G2/G4 的前提成立，G3 的前提部分错误，需要改写。**

---

## 二、必须修正（6 处）

### C-1【事实错误】G3 的上传入口不是 `<input type="file">`，而是动态创建

**规格 2.3 写**：
> **多选**：`<input type="file">` 加 `multiple`

**代码实际**（`CategoryView.vue:311-340`）：

```js
async function uploadDocument() {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = [...].join(',')
  input.onchange = async () => { ... }
  input.click()
}
```

上传入口是**每次点击时动态创建**的 input，不在模板里。

**影响**：
1. 加 `multiple` 不能只改模板，要改这个函数；
2. **Playwright 的 `setInputFiles()` 无法直接定位它**（选择器抓不到未挂载到 DOM 的 input），
   必须改用 `page.waitForEvent('filechooser')` 方案；
3. 规格里"E2E：`setInputFiles` 多文件"这条判据**不可实现**，必须改写。

**修正建议**：
- 规格 2.3 改为：「上传入口由 `CategoryView.uploadDocument()` 动态创建 input，
  需改为模板内常驻 `<input type="file" multiple>`（或改用 `showOpenFilePicker`）；
  推荐改模板常驻，因为 E2E 与可访问性都更好」；
- 判据改为：「E2E 用 `filechooser` 事件或常驻 input 的 `setInputFiles`」。

**推荐方案**：把动态创建改成模板常驻隐藏 input（`class="sr-only"`，与 `AttachmentPanel.vue:45`
的写法一致）。这样：
- E2E 可用 `setInputFiles`，稳定；
- 键盘可访问（`<label>` 关联）；
- 与项目既有模式统一。

### C-2【事实错误】G1 的拦截路径漏了"编辑态内切换版本"

**规格 2.1 写**：
> 1. 浏览器内路由跳转（点侧栏、点面包屑、浏览器后退）→ 用路由守卫拦截；
> 2. 关闭标签页/刷新 → 用 `beforeunload` 拦截。

**代码实际**：`DocumentReader.vue` 的编辑态由 `editing` ref 控制，切换版本走
`watch(() => [props.version?.id, ...])`，**不触发路由跳转**。

也就是说存在第三条路径：**在编辑状态下点版本时间线切换版本**，当前代码会直接
`editing.value = false` + `draft.value = props.modelValue`，**静默丢弃未保存内容**。

**影响**：规格只覆盖路由与卸载，漏了组件内状态切换，而这恰恰是最容易误触的路径
（版本时间线就在编辑器旁边）。

**修正建议**：规格 2.1 增加第 3 条：
> 3. 编辑态内切换版本（点版本时间线）→ 在 `watch` 里先判脏，脏则弹确认，取消则不切换。

并增加判据：「编辑中切换版本 → 弹确认，取消则仍停留在原版本且内容保留」。

### C-3【必须修正】G1 的"全局脏标记"与路由守卫的时序问题未定义

**规格 2.1 写**：
> 路由守卫：`router.beforeEach` 检查全局脏标记，脏则 `ui.confirm`

**问题**：`router/index.js:96` 已有 `beforeEach`，且它**返回的是路由对象或 `true`**。
新增脏检查要 `await ui.confirm(...)`，而 `ui.confirm` 是 Pinia store 的方法，
在 router 模块里调用需要 `useUiStore()`——**但 Pinia 实例在 router 之后才安装**
（`main.js` 里 `app.use(pinia)` 的顺序）。

**风险**：在 `beforeEach` 里直接 `useUiStore()` 会拿到未激活的 store，抛
`getActivePinia() was called but there was no active Pinia`。

**修正建议**：规格需明确实现方式，二选一：
- **方案 A（推荐）**：脏标记用**普通模块级单例**（`utils/dirty.js` 导出 `ref`），
  不依赖 Pinia；确认弹窗用 `window.confirm()` 或把 confirm 的 UI 状态也放模块级；
- 方案 B：在 `main.js` 里把 `useUiStore()` 的实例传给 router 的 setup 函数。

方案 A 更简单，且 `beforeunload` 本来就不能用异步弹窗，天然需要模块级状态。

### C-4【必须修正】G2 的判据"能被 openpyxl 打开"无法在 E2E 里断言

**规格三、验收判据写**：
> G2 | 下载的文件能被 `openpyxl` 打开且含错误行号 | pytest（后端已有）+ E2E 断言文件名与大小

**问题**：E2E 是 Playwright（Node 环境），没有 `openpyxl`。这条判据要么降级为
「断言文件名 + 非零字节」，要么在 pytest 里做（但 pytest 测不到前端下载行为）。

**修正建议**：
- E2E 判据改为：「点下载 → 捕获 `download` 事件 → 断言文件名匹配 `导入错误_.*\.xlsx` 且大小 > 0」；
- 另加一条 pytest 断言 `detail.report` 解码后是合法 zip（`PK\x03\x04` magic），
  确保后端产出的是真 xlsx。

### C-5【必须修正】G3 批量上传的"部分失败"与文档创建接口不匹配

**规格 2.3 写**：
> 遇白名单外扩展名 → 该文件失败但**不中断其余文件**，最后汇总失败清单

**问题**：`documentsApi.create()` 是**单个文件**接口。批量时前端循环调用 N 次，
每次独立事务。这在"部分成功"语义下没问题，但规格没写清楚：

1. **标题冲突**怎么办？批量上传 3 个同名文件（如 `a.txt` 从不同目录）→ 3 个同名文档，
   规格 6.2 说"标题默认取文件名（去扩展名），可修改"，但批量场景下**没有修改机会**；
2. **上传中途网络中断**，已成功的 N 个不回滚——规格第四节"回滚"里说了"用户仍可逐个上传"，
   但没说清"部分成功是预期行为还是故障"。

**修正建议**：规格 2.3 补充：
- 批量上传**不检查重名**，允许创建同名文档（与单文件上传行为一致）；
- 明确"部分成功是预期行为"：批量上传不是事务，已成功的保留，失败的列在汇总里；
- 判据增加：「3 个文件中有 1 个非法扩展名 → 2 个成功创建 + 1 个失败提示」。

### C-6【必须修正】G4 改规格后，`deploy/README.md` 与演练脚本可能仍有矛盾表述

**规格 2.4 只改了设计规格第 11 节**，但需要确认其他文档没有残留"每周增量"表述。

**已核实**：`deploy/README.md` 与 `drill_restore.ps1` 未出现"每周增量"字样，
**当前无矛盾**。但规格应写明"同步检查其他文档"，避免以后改回。

**修正建议**：规格 2.4 末尾加一句：「修改后需 `grep -rn "每周增量" docs/ deploy/`
确认为零，防止其他文档残留旧表述」。

---

## 三、建议补充（4 处，不阻塞）

### S-1 缺少"脏标记的生命周期"定义

规格没说清脏标记何时创建/销毁。建议明确：
- 进入编辑态 → 建立脏标记（初始 false）；
- 内容变更 → true；
- 保存成功 → false；
- 取消编辑 / 离开页面 / 组件卸载 → 销毁。

### S-2 缺少 RowDrawer 的具体判脏规则

`RowDrawer.vue` 的 `values` 是 `reactive({})`，打开时从 `props.row` 填充。
判脏需要"与初始快照比较"，规格只写了"仅当有字段被修改且未提交时拦截"，没写怎么比。
建议：打开时 `JSON.stringify(values)` 存快照，`submit`/`close` 时比较。

### S-3 缺少拖拽的视觉反馈规格

规格说"`dragover` 时高亮"，但没定义高亮的样式与文案。建议：
- 高亮用 `outline: 2px dashed var(--accent)`；
- 显示文案「松开以上传新版本」/「松开以批量上传」；
- `dragleave` 时清除。

### S-4 缺少 `beforeunload` 的浏览器兼容说明

现代浏览器**不允许自定义 `beforeunload` 文案**，只能显示通用提示。
规格"文案固定为：`有未保存的修改，确定离开？`"只对路由守卫有效。
建议在规格里注明这个限制，避免验收时误判"文案不对"。

---

## 四、前提验证通过（5 处）

| 规格声明 | 验证结果 | 证据 |
| --- | --- | --- |
| G2 后端已生成 xlsx 并塞进 `detail.report` | ✅ 成立 | `routes/tables.py:297` `_encode_report()` base64 编码 |
| `saveBlob()` 已存在可复用 | ✅ 成立 | `api/client.js:118` |
| `ui.confirm()` 返回 `Promise<boolean>` | ✅ 成立 | `store/ui.js:28-40` |
| 后端导入有 `build_error_report()` 且带样式 | ✅ 成立 | `services/table_import.py:515` |
| 规格 11 原文确为"每周增量备份" | ✅ 成立 | 已修正为每日全量（Task1） |

---

## 五、评审决定

**有条件通过。** 开工前必须完成：

1. 按 C-1 改写 G3 的上传入口方案（**推荐改模板常驻 input**）；
2. 按 C-2 补 G1 的第三条拦截路径；
3. 按 C-3 确定脏标记的实现方式（**推荐方案 A：模块级单例**）；
4. 按 C-4 修正 G2 的 E2E 判据；
5. 按 C-5 补充批量上传的部分成功语义；
6. 按 C-6 补充 G4 的文档一致性检查。

S-1~S-4 建议在实现时一并处理，不单独阻塞开工。

**风险提示**：C-1 与 C-3 是"会返工"级别的错误。若不先改规格就开工，
G3 的 E2E 会写不出来（选择器抓不到动态 input），G1 的守卫会在运行时报 Pinia 未激活。
