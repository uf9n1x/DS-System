# 阶段十四规格评审报告

- 日期：2026-12-07
- 评审对象：`docs/superpowers/specs/2026-12-07-phase14-ux-and-export-fixes.md`
- 评审方式：逐条对照代码只读核对（未改任何实现）
- 结论：**有条件通过**，5 处必须修正、5 处建议补充

---

## 一、前提核实

| 编号 | 结论 | 关键证据 |
| --- | --- | --- |
| P14-01 | 成立 | `CategoryView.vue:587-591` 无条件 `nextTick` 聚焦「更多」；`:606-610` 对任何外部点击调用 `closeMore()` |
| P14-02 | 成立 | `AclPanel.vue:10/28/43/45/72` 直接渲染英文权限枚举 |
| P14-03 | 成立，入口不完整 | `nodes.py:_payload()` 无展示元数据；根分类走 `build_tree()`，非根走 `node_children()`，两者都要覆盖 |
| P14-04 | 成立 | 40 字段→39 个筛选框；`DataTable.vue` 只有表头 sticky，无首列/操作列固定 |
| P14-05 | 成立，且已覆盖同类 | `tables.py:336` `X-Template-Note`、`:379-381` `X-Export-Hint` 都含中文 |
| P14-06 | 成立 | 后端 `include_attachments` 返回 `.zip`；前端 `TableView.vue:563` 恒命名 `.xlsx` |
| P14-07 | 成立 | `DocumentReader.vue:45` 用 `can_edit_text` 控制正文；后端该字段要求 edit 权限 |

---

## 二、必须修正（已并入规格）

- **C-1 焦点恢复条件会破坏现有 ESC 用例**：改为 `closeMore({ restoreFocus })`，ESC 传 true，
  外部点击与 `run(action)` 传 false；禁止在菜单卸载后再判断 activeElement。
- **C-2 P14-03 必须覆盖 `/tree` 与 `/children`**：先建批量映射，禁止在 `_payload()` /
  `serialize_node()` 内按节点查库；补 1 与 50 子节点的查询次数对比测试。
- **C-3 `child_count` 不得泄漏隐藏节点**：按当前用户可见子节点数统计；受限节点返回键集合不新增字段。
- **C-4 sticky 细节**：`border-collapse: separate`、不透明背景、z-index 分层、内层省略、
  `elementFromPoint` 验证操作列未被遮挡。
- **C-5 Markdown 依赖与测试输入**：固定 `markdown-it` + `dompurify`；
  E2E 图片用 `data:image/png;base64`，不依赖外网。

## 三、建议补充（已采纳）

- S-1 权限映射抽公共工具，并断言 option value 仍为英文、显示为中文。
- S-2 四个自定义头加入 CORS `expose_headers`；pytest 补 latin-1 可编码断言。
- S-3 已生效 chips 限高 2 行，超出折叠。
- S-4 md 缩进保真受 `normalize_text()` 限制，本阶段只保证标题/段落/列表/fenced code/表格；
  外链图片加 `lazy` 与 `no-referrer`。
- S-5 补分类页「删除」确认弹窗焦点用例。

## 四、同类入口复核

- 其他页面的 `onDocumentClick` 只关闭菜单、不恢复焦点：`DocumentView.vue:377`、
  `TableView.vue:588`、`TopBar.vue:164`，无同类抢焦点问题。
- 中文自定义响应头仅 `X-Template-Note` 与 `X-Export-Hint` 两处；`Content-Disposition`
  已由 `backend/utils/http.py:31` 处理。
- 固定扩展名错配仅导出含附件一处；模板与错误报告命名与内容一致。
- `can_edit_text` 仅 `DocumentReader.vue` 用于预览分支，修复集中在该组件。

## 五、风险提示

- P14-03 涉及 `/tree`、`/children` 与权限裁剪，最容易出现“接口变慢但页面正常”的隐性回归。
- P14-04 几何量测试只能证明位置，需同时证明无遮挡。
- P14-07 外部图片自动加载有隐私风险；md 缩进保真度受现有抽取逻辑限制。
