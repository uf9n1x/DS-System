# 健康检查 503 误伤 E2E 与部署探活

- **发现时间**：2026-12-07 09:00
- **发现方式**：跑 B6 收尾 E2E 时，Playwright 报
  `Error: Timed out waiting 180000ms from config.webServer`，
  看起来像"前端 dev server 起不来"。
- **真实原因**：后端 `/api/auth/health` 返回 **503**，Playwright 的
  `webServer.url` 探活一直不通过。
- **根因归属**：B5 运维就绪（`101cd22`）引入的**语义设计缺陷**，不是环境问题。

## 一、现场证据

```text
$ curl -s http://127.0.0.1:5099/api/auth/health | python -m json.tool
{
  "checks": {
    "backup_age": "stale: 64.1h > 48h",     ← 唯一非 ok 项
    "db": "ok", "disk_free": "ok", "uploads": "ok", "mysqldump": "ok", ...
  },
  "status": "degraded"
}
HTTP=503
```

备份最后一次成功是 2026-12-04 16:35，到 12-07 09:00 已 64 小时，
超过 `HEALTH_MAX_BACKUP_AGE_HOURS=48`。

## 二、为什么这是设计缺陷而不是"数据没维护好"

B5 当初已经想到「首次部署没有备份不能让探活 503」，为此加了 `warn:` 前缀语义。
但**漏了对称的一半**：「有备份但过期」同样属于**运维待办**，
却仍然直接降级。

这导致一个荒谬的结果：

> 服务完全正常（数据库通、上传目录可写、mysqldump 在、表结构完整），
> 只因为"昨天忘了点备份"，健康检查就宣告服务不可用。

而健康检查的消费方有两个，都只关心"服务能不能用"：

| 消费方 | 用途 | 备份过期是否应影响 |
| --- | --- | --- |
| Playwright `webServer.url` | E2E 前置探活 | ❌ 不应 |
| 部署脚本 / 负载均衡 | 判断实例是否可接流量 | ❌ 不应 |

备份过期应该被告警系统或运维看板消费，**不该劫持可用性信号**。

## 三、修复

`backend/services/health.py`：

- **降级条件只保留可用性项**：`db` / `tables` / `uploads` / `backups` /
  `mysqldump` / `legacy_tables`。
- `disk_free` / `backup_age` / `audit_rows` 三项移出降级条件，
  改为汇总进新增的 `warnings` 列表：

```json
{
  "status": "healthy",
  "checks": { "backup_age": "stale: 64.1h > 48h", ... },
  "warnings": ["backup_age: stale: 64.1h > 48h"]
}
```

信息一点没丢，只是不再把运维待办当成服务故障。

## 四、测试调整（语义变更必须落到用例上）

| 用例 | 原断言 | 新断言 |
| --- | --- | --- |
| `test_health_degraded_when_backup_too_old` | `status == 'degraded'` | `status == 'healthy'` + `backup_age` 进 warnings |
| `test_health_disk_threshold_is_configurable` | `status == 'degraded'` | `status == 'healthy'` + `disk_free` 进 warnings |
| `test_health_audit_rows_threshold` | `status == 'degraded'` | `status == 'healthy'` + `audit_rows` 进 warnings |
| `test_health_warnings_never_cause_503`（新增） | — | 备份过期 30 天 + 磁盘阈值 1PB → 仍 `healthy`，warnings ≥ 2 |

## 五、验证

```text
修复后 curl: HTTP=200
  "warnings": ["backup_age: stale: 64.1h > 48h"]

pytest            454 passed（原 446 + B6 六例 + 本修复一例，其中一例为改写）
Vitest            51 passed
E2E               25 passed / 0 skipped（此前 180s 超时）
```

## 六、教训

**告警与可用性必须是两个信号。** 把所有"不正常"都塞进一个 `status` 字段，
最终一定会出现"运维待办打死服务探活"这种误伤。

判断标准很简单：

> 这个问题发生时，用户还能不能正常用这个系统？
> 能 → 进 warnings；不能 → 才降级。

按这个标准，`disk_free` 也值得再想一层：磁盘剩 1.5GB 时服务仍可用，
所以它进 warnings 是对的；但如果真降到 0，写库会失败，
那时 `db` 检查自然会失败，降级由可用性项兜住，逻辑仍然自洽。

## 七、连带发现：E2E 清理钩子位置错误

排查上传文件增长时发现 `backend/uploads` 多了 2 份文件（`sample.docx` / `sample.pdf`），
`ds_system_e2e` 残留 12 个节点 + 2 个文档。

**根因**：清理钩子写在 `frontend/e2e/smoke.spec.js` 的 `test.afterAll` 里。
Playwright 的 `afterAll` 是**按文件**执行的 —— smoke 跑完清一次，
之后 `ui-regression.spec.js` 又造数据，再没人清。

**修复**：移到 `playwright.config.js` 的 `globalTeardown`
（新增 `frontend/e2e/global-teardown.js`），无论跑几个 spec、顺序如何，收尾只执行一次。

**验证**：

```text
跑前 uploads 1725 → 跑后 uploads 1725（零增长）
ds_system_e2e: nodes 0 / documents 0 / table_meta 0 / users 1(admin)
```

顺带说明：`e2e_cleanup` 本身的逻辑是对的（dry-run 与 `--apply` 都正确识别 12 个节点），
错的只是**调用时机**。这也是为什么修复只改了钩子位置，没动清理逻辑。
