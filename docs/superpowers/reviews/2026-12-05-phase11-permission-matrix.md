# 阶段十一权限矩阵复核

- 生成时间：2026-12-04 14:53:48
- 探针库：`ds_system_p11probe` / `ds_data_p11probe`（一次性，未写业务库）
- 接口数：**64 个路由 / 67 行探测**，角色数：8
  - 差异原因：`nodes.get.hidden`、`nodes.children.hidden`、`search.hidden` 三行是对同一路由的“越权视角”重复探测，
    不是独立路由；`ENDPOINTS` 共 67 项，`app.url_map` 中 `/api/` 路由共 64 个（阶段十二 Task8 校正）。

| 接口 | admin | mgr | ed | ro | none | hidden | pending | disabled |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| auth.health | 200 | 200 | 200 | 200 | 200 | 200 | N/A | N/A |
| auth.me | 200 | 200 | 200 | 200 | 200 | 200 | N/A | N/A |
| auth.login | 401 | 401 | 401 | 401 | 401 | 401 | N/A | N/A |
| auth.register | 201 | 201 | 201 | 201 | 201 | 201 | N/A | N/A |
| auth.change-password | 400 | 400 | 400 | 400 | 400 | 400 | N/A | N/A |
| admin.users.get | 200 | 403 | 403 | 403 | 403 | 403 | N/A | N/A |
| admin.users.post | 201 | 403 | 403 | 403 | 403 | 403 | N/A | N/A |
| admin.users.put | 404 | 403 | 403 | 403 | 403 | 403 | N/A | N/A |
| admin.groups.get | 200 | 403 | 403 | 403 | 403 | 403 | N/A | N/A |
| admin.groups.post | 201 | 403 | 403 | 403 | 403 | 403 | N/A | N/A |
| admin.groups.put | 200 | 403 | 403 | 403 | 403 | 403 | N/A | N/A |
| admin.groups.delete | 200 | 403 | 403 | 403 | 403 | 403 | N/A | N/A |
| admin.backup.get | 200 | 403 | 403 | 403 | 403 | 403 | N/A | N/A |
| admin.backup.post | 201 | 403 | 403 | 403 | 403 | 403 | N/A | N/A |
| admin.audit | 200 | 403 | 403 | 403 | 403 | 403 | N/A | N/A |
| admin.access.list | 200 | 200 | 403 | 403 | 403 | 403 | N/A | N/A |
| admin.access.review | 200 | 409 | 409 | 409 | 409 | 409 | N/A | N/A |
| access.request.mine | 200 | 200 | 200 | 200 | 200 | 200 | N/A | N/A |
| access.request.create | 409 | 201 | 201 | 201 | 409 | 201 | N/A | N/A |
| nodes.tree | 200 | 200 | 200 | 200 | 200 | 200 | N/A | N/A |
| nodes.restricted | 200 | 200 | 200 | 200 | 200 | 200 | N/A | N/A |
| nodes.get | 200 | 200 | 200 | 200 | 200 | 200 | N/A | N/A |
| nodes.get.hidden | 200 | 404 | 404 | 404 | 404 | 200 | N/A | N/A |
| nodes.children | 200 | 200 | 200 | 200 | 403 | 403 | N/A | N/A |
| nodes.children.hidden | 200 | 404 | 404 | 404 | 404 | 404 | N/A | N/A |
| nodes.post | 201 | 201 | 403 | 403 | 403 | 403 | N/A | N/A |
| nodes.put | 200 | 200 | 403 | 403 | 403 | 403 | N/A | N/A |
| nodes.delete | 200 | 200 | 403 | 403 | 403 | 403 | N/A | N/A |
| nodes.acl.get | 200 | 200 | 403 | 403 | 403 | 403 | N/A | N/A |
| nodes.acl.post | 201 | 201 | 403 | 403 | 403 | 403 | N/A | N/A |
| nodes.acl.delete | 200 | 200 | 403 | 403 | 403 | 403 | N/A | N/A |
| nodes.acl.panel | 200 | 200 | 403 | 403 | 403 | 403 | N/A | N/A |
| nodes.acl.explain | 200 | 200 | 200 | 200 | 403 | 403 | N/A | N/A |
| nodes.acl.principals | 200 | 200 | 403 | 403 | 403 | 403 | N/A | N/A |
| tables.get | 200 | 200 | 200 | 200 | 403 | 403 | N/A | N/A |
| tables.create | 201 | 201 | 403 | 403 | 403 | 403 | N/A | N/A |
| tables.put | 200 | 200 | 403 | 403 | 403 | 403 | N/A | N/A |
| tables.delete | 200 | 200 | 403 | 403 | 403 | 403 | N/A | N/A |
| tables.import | 400 | 400 | 400 | 400 | 400 | 400 | N/A | N/A |
| rows.list | 200 | 200 | 200 | 200 | 403 | 403 | N/A | N/A |
| rows.create | 201 | 201 | 201 | 403 | 403 | 403 | N/A | N/A |
| rows.update | 200 | 200 | 200 | 403 | 403 | 403 | N/A | N/A |
| rows.delete | 200 | 200 | 200 | 403 | 403 | 403 | N/A | N/A |
| rows.import | 400 | 400 | 400 | 403 | 403 | 403 | N/A | N/A |
| tables.export | 200 | 200 | 200 | 200 | 403 | 403 | N/A | N/A |
| attachments.list | 200 | 200 | 200 | 200 | 403 | 403 | N/A | N/A |
| attachments.upload | 201 | 201 | 201 | 403 | 403 | 403 | N/A | N/A |
| attachments.delete | 200 | 200 | 200 | 403 | 403 | 403 | N/A | N/A |
| attachments.download | 200 | 200 | 200 | 200 | 403 | 403 | N/A | N/A |
| doc.get | 200 | 200 | 200 | 200 | 403 | 403 | N/A | N/A |
| doc.create | 201 | 201 | 403 | 403 | 403 | 403 | N/A | N/A |
| doc.put | 200 | 200 | 200 | 403 | 403 | 403 | N/A | N/A |
| doc.delete | 200 | 200 | 403 | 403 | 403 | 403 | N/A | N/A |
| doc.content.put | 200 | 200 | 200 | 403 | 403 | 403 | N/A | N/A |
| doc.version.post | 201 | 201 | 201 | 403 | 403 | 403 | N/A | N/A |
| doc.download | 200 | 200 | 200 | 200 | 403 | 403 | N/A | N/A |
| doc.preview | 200 | 200 | 200 | 200 | 403 | 403 | N/A | N/A |
| doc.rollback | 201 | 201 | 403 | 403 | 403 | 403 | N/A | N/A |
| search | 200 | 200 | 200 | 200 | 200 | 200 | N/A | N/A |
| search.hidden | 200 | 200 | 200 | 200 | 200 | 200 | N/A | N/A |
| notifications.get | 200 | 200 | 200 | 200 | 200 | 200 | N/A | N/A |
| notifications.read | 404 | 404 | 404 | 200 | 404 | 404 | N/A | N/A |
| notifications.read_all | 200 | 200 | 200 | 200 | 200 | 200 | N/A | N/A |
| recycle.list | 200 | 200 | 200 | 200 | 200 | 200 | N/A | N/A |
| recycle.restore | 200 | 404 | 404 | 404 | 404 | 404 | N/A | N/A |
| recycle.purge | 404 | 404 | 404 | 404 | 404 | 404 | N/A | N/A |
| auth.logout | 200 | 200 | 200 | 200 | 200 | 200 | N/A | N/A |

说明：

- `N/A` 表示待审核/停用账号无法登录。
- 写操作为各角色独立构造资源，避免串行副作用。
- `auth.register` 使用按角色区分的用户名，避免唯一冲突。
- `auth.login` 使用错误密码，验证 401 拒绝路径；登录成功路径由测试基座覆盖。
