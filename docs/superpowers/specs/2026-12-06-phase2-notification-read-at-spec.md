# 二期 B2 规格增补：通知已读时间

- 日期：2026-12-06
- 归属：阶段十二 Wave B 候选 B2（D-2 决策排序第三）
- 状态：**已实现**
- 前置：B1 已完成，全量 pytest 433 passed

---

## 一、目标

`notifications` 现在只有布尔 `is_read`。这够"知道读没读"，但不够：

1. 用户想知道"这条是什么时候读的"（尤其是审批类通知，需要回溯处理时点）；
2. 运维想统计"平均多久才被读"（判断通知是否有效）；
3. 未来要做"未读超时提醒"，必须有读时间的起点/终点。

目标：新增 `read_at`（可空时间戳），把 `is_read` 保留为**派生布尔**（= `read_at is not null`），
保证旧代码/旧数据/旧接口全部不破。

## 二、行为契约

### 2.1 数据模型

| 列 | 类型 | 可空 | 说明 |
| --- | --- | --- | --- |
| `is_read` | BOOLEAN | 否，默认 false | **保留**，由服务层维护，始终与 `read_at` 一致 |
| `read_at` | DATETIME | 是，默认 NULL | 首次标记已读的时间；未读为 NULL |

**为什么保留 `is_read` 而不是替换**：`is_read` 已被 `ix_notifications_user_read`
复合索引使用（`user_id, is_read, created_at`）；直接删列会让未读数查询失去索引，
且现有 12 处代码与前端字段都要改。保留派生布尔是"零风险扩张"。

### 2.2 写入规则

- `mark_read(user, id)`：若 `read_at` 为空，则同时设 `read_at = now`、`is_read = True`；
  若已读（`read_at` 非空），**不覆盖**时间（幂等，保留首次阅读时间）。
- `mark_all_read(user)`：对 `is_read = false` 的记录批量设 `read_at = now`、`is_read = True`。
- 新建通知：`is_read = False`，`read_at = NULL`。

### 2.3 接口

`Notification.to_dict()` 增加 `read_at`（ISO 字符串或 null）。其余字段不变。

新增统计能力（服务层，不暴露新路由）：

```python
read_stats(user, days=30) -> {
    'total': 条数,
    'read': 已读条数,
    'avg_read_seconds': 平均已读耗时（秒，保留 1 位小数；无已读记录为 None),
    'p90_read_seconds': P90 已读耗时,
}
```

统计口径：只统计 `read_at >= created_at` 且 `created_at >= now - days` 的记录。

### 2.4 迁移

新增列 + **存量回填**：已有 `is_read = true` 的记录（存量无法还原真实阅读时间），
回填策略为 `read_at = created_at`（保守：视为"收到即读"），并在迁移输出中报告回填条数。

迁移脚本：`backend/scripts/migrate_b2_read_at.py`，幂等（列已存在则跳过建列，只回填缺失值）：

```powershell
.venv\Scripts\python.exe -m backend.scripts.migrate_b2_read_at --dry-run
.venv\Scripts\python.exe -m backend.scripts.migrate_b2_read_at --apply
```

### 2.5 保留期

通知与审计一样会无限增长，但**本次不做删除**（避免与 B5 审计归档同批次引入两个删除逻辑）。
`read_stats` 的 `days` 参数已为将来的保留策略预留口径。

## 三、验收判据

1. 新通知 `read_at` 为 NULL，`is_read` 为 false；
2. `mark_read` 后 `read_at` 非空，`is_read` 为 true；再次 `mark_read` 不改变 `read_at`；
3. `mark_all_read` 把该用户所有未读的 `read_at` 设为同一批次的非空时间，已读记录时间不变；
4. 接口 `to_dict()` 含 `read_at`，未读时为 null；
5. `read_stats` 在无已读记录时 `avg_read_seconds` 为 None，不抛异常；
6. 迁移脚本 dry-run 不写库；apply 后 `is_read = true` 的记录 `read_at` 全部非空；
7. 迁移脚本二次执行不重复回填（幂等）；
8. `is_read` 与 `read_at` 在所有路径上保持一致（有测试专门断言）。

## 四、回滚

| 场景 | 回滚 |
| --- | --- |
| `read_at` 逻辑有问题 | 代码回退即可（列留着无害，SQLAlchemy 不映射就不会读） |
| 想彻底去掉列 | `ALTER TABLE notifications DROP COLUMN read_at`（先确认无代码引用） |
| 回填策略被质疑 | 把 `read_at` 全部置 NULL 重新按新策略回填（脚本支持 `--reset`） |

## 五、明确不做

| 项 | 原因 |
| --- | --- |
| 通知删除/保留期 | 与 B5 归档同批引入两个删除逻辑风险叠加，延后 |
| 每用户阅读偏好（免打扰） | 需求未提出 |
| 通知推送（邮件/IM） | 需外部凭据，超出二期 |
| `read_at` 加索引 | 当前查询只按 `user_id`+`is_read`；统计用 `days` 过滤走 `created_at` 索引已有 |

---

## 六、实施结果（2026-12-06 回写）

**已交付。全量 pytest 433 → 446 passed（+13）；Vitest 37 passed；E2E 23 passed / 0 skipped。**

### 6.1 改动清单

| 文件 | 改动 |
| --- | --- |
| `models/notification.py` | 新增 `read_at`（可空 DATETIME）；`to_dict()` 增加 `read_at`，`is_read` 强制转 bool |
| `services/notifications.py` | 新增 `_now_seconds()`；`notify` 显式置 `read_at=None`；`mark_read` 幂等且不覆盖首次时间；`mark_all_read` 同批次时间戳；新增 `read_stats()` |
| `scripts/migrate_b2_read_at.py`（新增） | 幂等迁移：无列则 ALTER，有 `is_read=1 AND read_at IS NULL` 则回填 `created_at`；支持 `--dry-run` / `--apply` / `--reset` |
| `frontend/src/views/NotificationsView.vue` | 已读通知显示「已读 + 时间」 |
| `tests/test_notification_read_at.py`（新增 13 例） | 见 6.3 |

### 6.2 实施中发现并修正的两个坑

1. **MySQL `DATETIME` 默认秒精度会把 `.78s` 四舍五入成下一秒**，导致
   "内存里的 `read_at`" 与 "库里读回的 `read_at`" 不相等，重复标记时会误判为新时间。
   修正：写入前统一 `replace(microsecond=0)`（`_now_seconds()`）。
2. **迁移脚本混用 ORM session 与 engine 连接会被 REPEATABLE READ 快照坑**：
   `count_pending()` 原用 `db.session.execute`，session 开启并保持事务快照，
   之后独立连接执行的 `UPDATE` 在本进程里"看不见"，测试直接读到 `None`。
   修正：迁移脚本全部改用 `db.engine.connect()`，不碰 ORM session。

### 6.3 验证

| 判据 | 用例 |
| --- | --- |
| 新通知 `read_at` 为 NULL | `test_new_notification_has_null_read_at` |
| `mark_read` 写入时间 | `test_mark_read_sets_read_at` |
| 重复标记不覆盖首次时间 | `test_mark_read_is_idempotent_and_keeps_first_time` |
| 批量已读同批次时间、已读不变 | `test_mark_all_read_sets_same_timestamp` |
| `is_read` 与 `read_at` 一致 | `test_is_read_stays_consistent_with_read_at` |
| 不能标记他人通知 | `test_mark_read_rejects_other_users_notification` |
| 未读筛选仍按 `is_read` | `test_unread_filter_uses_is_read` |
| 无已读时统计为 None | `test_read_stats_without_read_records` |
| 平均值 / P90 正确 | `test_read_stats_computes_average_and_p90` |
| 时间窗口生效 | `test_read_stats_respects_days_window` |
| 迁移幂等 | `test_migration_is_idempotent` |
| 回填 `created_at` | `test_migration_backfills_with_created_at` |
| dry-run 不写库 | `test_migration_dry_run_does_not_write` |

### 6.4 业务库迁移执行记录

```
已执行：
  read_at 列状态：本次新建
  待回填条数：0
  实际回填条数：0
```

迁移后复核：`notifications` 共 2 行、`read_at` 列已存在、`is_read=1 AND read_at IS NULL` 为 0。
（存量恰好没有已读记录，因此回填 0 条。）

### 6.5 回滚预案（已验证可用）

代码回退即可；列留着无害。若要彻底去掉：
`ALTER TABLE notifications DROP COLUMN read_at;`（先确认代码无引用）。
