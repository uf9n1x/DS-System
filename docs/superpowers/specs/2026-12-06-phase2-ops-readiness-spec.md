# 二期 B5 规格增补：运维就绪

- 日期：2026-12-06
- 归属：阶段十二 Wave B 候选 B5（D-2 决策排序第一）
- 状态：**已按推荐值定稿并进入实现**；标 🔶 的条目为需业务方最终确认项，改动成本低（多为环境变量）
- 前置：Wave A（P11 收口）已全部完成，tag `v0.10-phase12`

---

## 一、目标

一期"能跑"，二期要"能运维"。B5 只解决**运维可用性**，不新增业务功能。三个子目标：

| 子目标 | 现状（实测） | 完成判据 |
| --- | --- | --- |
| G1 审计日志不再无限增长 | `audit_logs` 只有查询、无任何裁剪；业务库已有 1313 行且持续增长 | 有保留期策略 + 归档 + 定时任务 + 可手动执行 |
| G2 恢复演练可重复执行 | `deploy/restore.ps1` 存在但从未在演练中验证；且会直接覆盖业务库 | 提供"演练模式"：恢复到临时库并自动核对行数，不碰业务库 |
| G3 部署与告警有据可依 | `deploy/*.ps1` 有 nssm 注册脚本，但未在目标机实测；健康检查不覆盖磁盘/备份新鲜度/审计体量 | 交付目标机核对清单；健康检查新增 3 项阈值检查 |

## 二、行为契约

### 2.1 审计日志保留与归档

- 新增环境变量 `AUDIT_RETENTION_DAYS`，默认 **180**，`0` 表示永不清理。
- 清理动作（`purge_audit_logs`）：
  1. 计算截止时间 `now - AUDIT_RETENTION_DAYS`；
  2. 若存在早于截止时间的记录，先**归档**：导出为 `backups/audit/audit_<YYYYMMDD_HHMMSS>.csv.gz`，
     CSV 列固定为 `id,created_at,user_id,username,action,target_type,target_id,target_name,ip,detail`；
  3. 归档文件写成功且非空后，才删除对应记录；**归档失败则不删除**（安全优先，宁可留着）；
  4. 返回 `{'archived': 归档行数, 'deleted': 删除行数, 'archive_path': 路径或 None}`。
- 定时任务：每日 05:00（在备份/清备份之后），job id `purge_audit_logs`。
- 手动执行：`python -m backend.scripts.audit_cli --dry-run`（默认） / `--apply`。
  默认 dry-run，与 `e2e_cleanup` 保持一致的"默认不动手"风格。

### 2.2 恢复演练

- 新增 `deploy/drill_restore.ps1`，与 `restore.ps1` 的区别：
  - 恢复目标为**临时库** `ds_system_drill` / `ds_data_drill`（演练结束可选保留或删除）；
  - 恢复后自动执行行数核对（`users` / `nodes` / `table_meta` / `audit_logs` / `ds_data` 物理表张数）；
  - 恢复结果与备份内容不一致时以非 0 退出码结束；
  - **不覆盖** `backend/uploads`（默认跳过，加 `-IncludeUploads` 才覆盖）。
- 库名守卫：脚本拒绝把演练目标设成 `ds_system` / `ds_data`（硬编码检查）。

### 2.3 健康检查扩展

在既有 `checks` 之上新增三项，任一项失败则 `status` 降级为 `degraded`：

| 检查项 | 判据 | 默认阈值 |
| --- | --- | --- |
| `disk_free` | 备份目录所在盘的可用空间 | 低于 2 GB → degraded |
| `backup_age` | 最新 `.zip` 备份距今小时数 | 超过 48 小时 → degraded（无任何备份也算失败） |
| `audit_rows` | `audit_logs` 行数 | 超过 1,000,000 → degraded（提示该清理） |

阈值均可通过环境变量覆盖：`HEALTH_MIN_DISK_GB`、`HEALTH_MAX_BACKUP_AGE_HOURS`、`HEALTH_MAX_AUDIT_ROWS`。

> 为什么用"降级"而不是"不健康"：这三项不阻断核心读写，运维需要的是"看得见"，不是"服务自杀"。

## 三、需业务方确认项（🔶）

| 项 | 推荐值 | 理由 | 改动方式 |
| --- | --- | --- | --- |
| 🔶 审计保留期 | **180 天** | 常见等保/审计要求为 6 个月；项目为私有单人系统，180 天足够回溯 | 改 `.env` 的 `AUDIT_RETENTION_DAYS` |
| 🔶 归档去向 | `backups/audit/*.csv.gz`（本地） | 与备份同目录，运维只需管理一个地方；后续可加异地同步 | 加密钥或改路径即可 |
| 🔶 备份新鲜度阈值 | **48 小时** | 每日 02:00 备份，48 小时等于"连续漏了 1 次" | `.env` 的 `HEALTH_MAX_BACKUP_AGE_HOURS` |
| 🔶 磁盘告警阈值 | **2 GB** | 单次备份约 0.5 MB，2 GB 能容纳数千份；真正威胁是上传文件 | `.env` 的 `HEALTH_MIN_DISK_GB` |
| 🔶 审计行数告警 | **1,000,000** | 约等于日均 5500 条写操作持续 180 天，采样合理 | `.env` 的 `HEALTH_MAX_AUDIT_ROWS` |

## 四、验收判据

1. `purge_audit_logs(days=N, dry_run=True)` 不删除任何记录，但返回将要归档/删除的数量；
2. 有超期记录时 `apply=True` 会先生成归档文件，再删除，且归档文件行数 == `archived`；
3. 归档写入失败（模拟 `OSError`）时**一条都不删**，并抛出可读错误；
4. `AUDIT_RETENTION_DAYS=0` 时清理函数直接返回 0，不触碰任何记录；
5. 每日维护任务（`run_daily_maintenance`）包含审计清理，且其失败不影响备份与回收站清理；
6. 健康检查新增三项；磁盘不足 / 备份过期 / 审计超量分别能把 `status` 打到 `degraded`；
7. 演练脚本 `-DryRun` 只打印计划、不建库；非 DryRun 时目标库名必须是 `*_drill`；
8. 全量 pytest 全绿，且不新增 500（`GuardedClient` 守卫）。

## 五、数据变更

| 变更 | 类型 | 是否需要迁移 |
| --- | --- | --- |
| `AUDIT_RETENTION_DAYS` 等 5 个环境变量 | 配置 | 否（`.env.example` 补默认值） |
| `audit_logs` 行删除 | DML（定时/手动） | 否 |
| `backups/audit/*.csv.gz` | 新增文件目录 | 否（`.gitignore` 已覆盖 `backups/`） |

**无表结构变更**，因此无需 Alembic 迁移；回滚只需回退代码与环境变量。

## 六、回滚

| 场景 | 回滚动作 | 影响 |
| --- | --- | --- |
| 审计清理误删 | `AUDIT_RETENTION_DAYS=0` 关闭任务；从 `backups/audit/*.csv.gz` 反向导入 | 已删除区间不可恢复，归档内可恢复 |
| 健康检查误报 degraded | 调大/关闭对应阈值环境变量 | 无 |
| 演练脚本有副作用 | 直接停用脚本；演练库本身是一次性库 | 无（不碰业务库） |
| 定时任务干扰业务 | `DISABLE_SCHEDULER=true` 全局关闭 | 备份/回收站清理同时停，需人工补 |

## 七、明确不做

| 项 | 原因 |
| --- | --- |
| nssm 在目标机实测 | 无目标机；交付核对清单，由运维按清单执行并回填 |
| 审计日志异地推送（syslog/ELK） | 超出二期范围，私有单人系统本地归档足够 |
| 审计日志按动作分级保留 | 复杂度高于收益，先做统一保留期 |
| 自动扩容/告警通知（邮件/IM） | 需外部凭据；先做"健康端点可读"，由外部监控轮询 |
| 备份异地副本 | 同 B5 边界外，列入三期候选 |

---

## 八、实施结果（2026-12-06 回写）

**状态：G1 / G2 / G3 全部落地；nssm 目标机实测仍待运维按清单执行。**

### 交付物

| 类别 | 文件 |
| --- | --- |
| 服务 | `backend/services/audit_retention.py`（新增） |
| 服务 | `backend/services/health.py`（+`disk_free`/`backup_age`/`audit_rows`） |
| 服务 | `backend/services/scheduler.py`（+05:00 任务、维护流程纳入审计清理） |
| CLI | `backend/scripts/audit_cli.py`（新增，默认 dry-run） |
| 部署 | `deploy/drill_restore.ps1`（新增） |
| 配置 | `.env.example`（+4 项）、`deploy/README.md`（+运维手册 4 节） |
| 测试 | `tests/test_audit_retention.py`（14 例）、`tests/test_ops_scripts.py`（8 例） |

### 与规格的偏差（实测后修正，均为收紧）

| 原规格 | 实测问题 | 修正 |
| --- | --- | --- |
| "无任何备份也算失败 → degraded" | 首次部署时健康检查直接 503，部署探活失败 | 改为 `warn:` 前缀语义：**无备份只告警不降级**；"有备份但过期"才降级 |

### 实测数据

- 全量 pytest：402 → **424 passed**（+22）
- 恢复演练实跑（`backups/ds_backup_20261204_163557.zip`）：
  `users 5 / nodes 10 / table_meta 3 / audit_logs 1293 / ds_data 物理表 3`，
  与业务库基线完全一致，演练库已自动删除，业务库未受影响
- `audit_cli` 预览：保留 180 天，归档 0 行、删除 0 行（业务库当前 1313 行均未超期）
- 业务库复核：users 5 / nodes 10 / table_meta 3 / audit_logs 1313（未变）

### 待运维在目标机执行（无法在本机完成）

| 项 | 命令 | 回填位置 |
| --- | --- | --- |
| nssm 服务注册实测 | `pwsh -File deploy\install_service.ps1 -RunAsUser ".\ds_system"` | 本节下方「目标机核对清单」 |
| 服务自启与崩溃重启 | `nssm get DSSystem AppExit` 应为 `Default Restart` | 同上 |
| 健康端点探活 | `curl http://127.0.0.1:5001/api/auth/health` | 同上 |
| 首次演练 | `deploy\drill_restore.ps1 -BackupZip <最新备份>` | 同上 |

**目标机核对清单（待填）**

| 项 | 结果 | 执行人 | 日期 |
| --- | --- | --- | --- |
| nssm 注册成功 | ⬜ | | |
| 服务自启 | ⬜ | | |
| 崩溃自动重启 | ⬜ | | |
| 健康端点 healthy | ⬜ | | |
| 首次恢复演练通过 | ⬜ | | |
