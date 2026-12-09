# 阶段十九规格：个人页与表格批量操作

- 日期：2026-12-09
- 状态：待评审
- 前置：阶段十八完成，tag `v0.18-phase18`；基线 pytest 490 / Vitest 138 / E2E 60
- 范围：**个人页（含改密合并）、行批量删除、选中导出**。
  不改数据库表结构、不改权限模型、不改上传白名单、不做真头像上传

## 一、背景

### 1.1 改密页缺陷（已核实）

- `frontend/src/views/ChangePasswordView.vue` 只有“保存”按钮，没有任何返回或取消入口，
  用户不想改密时只能依赖浏览器后退。
- `frontend/src/router/index.js` 的全局守卫在 `must_change_password` 为真时，
  会把除 `changePassword` 以外的所有路由强制打回该页；被强制改密的用户因此被锁死，
  除浏览器后退外没有出路。
- 该页是独立全屏路由（不套 `AppLayout`），没有顶栏与侧栏，用户失去导航上下文。

### 1.2 缺少个人页

- 已有 `users.email` 字段（唯一、可空），注册时采集，管理员用户页可见；
  但用户**无法自助修改邮箱**，也没有任何个人资料页面。
- 顶栏头像只是用户名首字母 + accent 底色，没有 `avatar` 字段，本阶段维持该方案。

### 1.3 表格缺少批量能力

- `DataTable.vue` 没有任何复选框，`TableView.vue` 无选中状态。
- 导出只能“整表”或“按当前筛选”，无法只导出选中行。
- 排序已经是服务端全量排序后再分页，行为正确，本阶段不改。

## 二、目标

1. 新增 `/profile` 个人页（套用 `AppLayout`，有顶栏、侧栏与面包屑）：
   展示用户名（只读）、角色、状态、注册时间；邮箱可自助修改。
2. 密码修改并入个人页：复用现有 `POST /api/auth/change-password`，
   成功后提示并重新登录；`/change-password` 保留为重定向，避免旧链接 404。
3. 解除强制改密的“锁死”：守卫改为跳转个人页并聚焦密码区。
4. 表格首列复选框：表头全选当前页、行选择、跨页保留、清空选择。
5. 批量删除：单事务删除选中行，附件一并清理；确认框说明行数与附件数。
6. 选中导出：仅导出选中行，支持 xlsx 与“含附件 ZIP”，与现有导出逻辑一致。

## 三、非目标

| 项 | 原因 |
| --- | --- |
| 真头像上传（`avatar` 字段、图片裁剪） | 需改表结构与上传白名单，与当前约束冲突；首字母头像已够用 |
| 修改用户名 | 用户名是登录凭据与审计主体，改名影响面大，另立阶段 |
| 修改角色/状态 | 属管理员权限，个人页只读展示 |
| 只排当前页 | 跨页顺序会错乱，现有全量排序后分页是正确行为 |
| 行删除进回收站 | 阶段十八已确认行删除为物理删除，本阶段只做批量入口，不改语义 |
| 批量修改行字段 | 无明确需求，先不做 |

## 四、方案

### 4.1 个人页

路由（`frontend/src/router/index.js`）：

```js
// AppLayout 子路由
{ path: 'profile', name: 'profile', component: ProfileView }
// 兼容旧链接
{ path: '/change-password', redirect: { name: 'profile', hash: '#password' } }
```

页面结构（`frontend/src/views/ProfileView.vue`）：

- 顶部：`PageHeader` 标题“个人设置”。
- 资料卡：用户名（只读）、角色（管理员/普通用户）、状态（正常/待审核/停用）、
  注册时间；邮箱为可编辑输入 + “保存邮箱”。
- 密码卡（`id="password"`，可锚点定位）：原密码、新密码、确认密码、强度条；
  按钮为“保存”与“取消”（取消清空表单，不跳转）。
- 改密成功：清空登录态并跳 `/login`，提示“密码已修改，请重新登录”。

后端（`backend/routes/auth.py`）：

```text
PATCH /api/auth/me
Body: { "email": "a@b.com" | "" }
200:  { "user": { id, username, email, role, status, must_change_password } }
400:  邮箱格式不正确 / 邮箱已存在
```

校验：

- `strip()` 后空字符串存为 `None`；
- 长度 ≤ 100；
- 匹配 `^[^@\s]+@[^@\s]+\.[^@\s]+$`；
- 唯一性检查排除自身；
- 写审计 `auth.update_profile`，`detail` 记录 `fields=['email']`。

### 4.2 强制改密流程

守卫改为：

```js
if (token && user?.must_change_password && to.name !== 'profile') {
  return { name: 'profile', hash: '#password' }
}
```

登录成功后的跳转同样改为 `{ name: 'profile', hash: '#password' }`。
`ProfileView` 挂载时若 `hash === '#password'`，滚动到密码卡并聚焦“原密码”。

顶栏（`TopBar.vue`）：“修改密码”菜单项改为“个人设置”，指向 `/profile`。
`AppLayout` 面包屑：新增 `profile → 个人设置`，移除 `changePassword` 分支。

### 4.3 表格复选框

`DataTable.vue` 新增：

- props：`selectedIds`（`Array<number>`）。
- 首个 sticky 列（宽 44px）：表头复选框 `aria-label="全选本页"`，
  行复选框 `aria-label="选择第 N 行"`；`indeterminate` 用 `:indeterminate` 属性绑定。
- 事件：`select-row(id, checked)`、`select-page(checked)`。

`TableView.vue`：

- `selectedIds` 用 `ref(new Set())`，**跨页保留**；翻页、排序、筛选不自动清空。
- 表头全选只作用于当前页；当前页已全选时再点取消当前页。
- 表格上方出现选中条（仅 `selectedIds.size > 0` 时）：
  `已选 N 行` + `导出选中` + `批量删除`（仅 `canEdit`）+ `清空选择`。
- 行删除、批量删除成功后从选中集合移除对应 id。

### 4.4 批量删除

后端：

```text
POST /api/tables/<table_id>/rows/batch-delete
Body: { "ids": [1, 2, 3] }
200:  { "deleted_rows": 2, "deleted_attachments": 3, "missing": [3] }
400:  ids 为空 / 超过 500 条 / 含非法值
403: 无 edit 权限
```

实现（`backend/services/table_rows.py` 新增 `delete_rows_bulk`）：

1. 校验并去重 ids，单次上限 **500**（与单页上限一致）。
2. 在 `ds_data` 用单条 `DELETE ... WHERE id IN (...)` 删除存在的行，
   返回实际删除数与缺失 id。
3. 对每个实际删除的 id 调用现有 `ROW_DELETE_HOOKS`，复用
   `purge_row_attachments` 清理附件记录与文件，返回清理数量。
4. `meta.row_count -= deleted_rows`，`flush`。
5. 路由层写审计 `table.row.batch_delete`，`detail` 含 `requested / deleted_rows /
   deleted_attachments`，随后 `commit`。

一致性说明：行在 `ds_data` 单事务删除，附件记录在同一 `ds_system` 会话删除；
物理文件沿用现有“先删文件再提交”的行为。若提交失败，数据库回滚但文件可能已删，
与单行删除的风险一致，本阶段不改变该语义。

前端确认文案：

- 选中行全部在当前页：`删除后不可恢复，选中的 N 行共 M 个附件也会一并删除，如有需要，请先下载保存`
- 选中行跨页（附件总数无法准确得知）：
  `删除后不可恢复，选中的 N 行及其附件会一并删除，如有需要，请先下载保存`

### 4.5 选中导出

后端扩展 `GET /api/tables/<table_id>/export`：

```text
新增参数：ids=1,2,3（逗号分隔）
- ids 存在时只导出这些行，忽略 f_ 筛选；
- 仍支持 sort_by / sort_dir / format / include_attachments；
- ids 上限 5000；非法 id 忽略，全部无效时返回 400；
- X-Export-Rows 返回实际导出行数。
```

服务层：

- `list_rows` 增加可选 `row_ids`，生成 `id IN (...)` 条件；
- `count_export_rows(meta, filters, row_ids)`；
- `export_table(..., row_ids=None)`，`_collect_rows` 透传 `row_ids`。

前端：

- 选中数 > 0 时，“导出”按钮与“导出含附件（ZIP）”菜单项都只导出选中行；
- 请求参数追加 `ids`，不再附带 `f_` 筛选；
- 成功提示：`已导出选中 N 行`（含 ZIP 时追加“ZIP 内含 Excel 与附件”）。

### 4.6 交互与可访问性

- 复选框点击区 ≥44px；焦点环 `2px accent + 2px offset`。
- 复选框列固定在首列，横向滚动时不移动；375 档不挤压操作列。
- 选中条在 375 档换行，不出现横向溢出。
- 动效 160–240ms，`prefers-reduced-motion` 下关闭。
- 不改已有 `data-test` / `aria-label` / 按钮文案；新增控件必须有可访问名称。

## 五、验收标准

1. `/profile` 可打开，展示用户名、角色、状态、注册时间，邮箱可改且唯一性校验生效。
2. 改密页不再独立存在；`/change-password` 重定向到 `/profile#password`。
3. 被强制改密的用户进入个人页即可看到密码卡，且能返回其他页面而不再被锁死。
4. 表格首列复选框可单选、全选当前页、跨页保留、清空。
5. 批量删除单事务删除行并清理附件，返回行数与附件数，审计可查。
6. 选中导出只导出选中行，xlsx 与含附件 ZIP 均可用。
7. 375 / 768 / 1440 三档无横向溢出，复选框与选中条不遮挡内容。
8. pytest / Vitest / E2E 全绿，`npm run build` 通过，业务库与 `backend/uploads` 零增长。

## 六、风险与取舍

| 风险 | 处置 |
| --- | --- |
| 删改密页导致旧链接 404 | 保留 `/change-password` 路由并重定向到 `/profile#password` |
| 强制改密被锁死 | 守卫目标改为 `profile`，页面内提供返回与取消 |
| 批量删除跨库非原子 | 行删除单事务；附件清理失败时记录告警，不阻断已删行 |
| 跨页选中后附件数不准 | 跨页时确认文案不报具体附件数，避免误导 |
| 选中导出绕过筛选 | ids 与 f_ 筛选互斥，前端选中态不发送筛选 |
| 复选框挤压 375 档 | 固定 44px 列宽，操作列保持 sticky，选中条换行 |

## 七、回滚

- 前端回退到 `v0.18-phase18` 即可恢复原改密页与无复选框表格。
- 后端新增接口与参数均为增量，回退代码后旧前端不受影响。
- 无数据库表结构变更，无需数据迁移。
