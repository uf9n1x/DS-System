# DS-System 部署与恢复手册

## 前置条件

- Windows Server 2019+ 或 Windows 10/11
- Python 3.11（项目 `.venv` 已就绪）
- MySQL 8.0.45，监听 127.0.0.1:3306
- nssm 2.24，路径 `C:\Tools\nssm\nssm.exe`

## 首次部署

1. 复制 `.env.example` 为 `.env`，填写数据库账号与 `ADMIN_INIT_PASSWORD`。
2. 初始化数据库：

```powershell
.\.venv\Scripts\Activate.ps1
.venv\Scripts\python.exe -m backend.scripts.init_db
```

3. 构建前端：

```powershell
cd frontend
npm install
npm run build
cd ..
```

4. 注册服务：

```powershell
net user ds_system "<强密码>" /add
pwsh -ExecutionPolicy Bypass -File deploy\install_service.ps1 -RunAsUser ".\ds_system"
```

`install_service.ps1` 会校验专用账号是否存在；未传 `-RunAsPassword` 时交互输入密码。仅本机调试可加 `-SkipAccount`，此时服务以 LocalSystem 运行。

5. 注册每日备份任务：

```powershell
pwsh -ExecutionPolicy Bypass -File deploy\backup_task.ps1
```

## 日常运维

- 服务启停：`Get-Service DSSystem`、`Restart-Service DSSystem`
- 日志：`logs\app.log`，按天轮转，保留 30 天
- 备份：`backups\ds_backup_*.zip`，保留 30 天
- 手动备份：管理员登录后调用 `POST /api/admin/backup`
- 启动自检：`.venv\Scripts\python.exe -m backend.scripts.check_env`
- 健康检查：`GET /api/auth/health`，`status=healthy` 才表示数据库、目录、备份工具与旧表全部正常
- 旧表清理：先备份，再执行 `.venv\Scripts\python.exe -m backend.scripts.cleanup_legacy --yes`

## 恢复

```powershell
pwsh -ExecutionPolicy Bypass -File deploy\restore.ps1 -BackupZip "D:\...\backups\ds_backup_20261203_020000.zip"
Restart-Service DSSystem
```

## 回滚

1. `Stop-Service DSSystem`
2. `git checkout <上一个可用提交>`
3. `frontend` 重新 `npm run build`
4. 如涉及表结构，执行对应阶段 `backend\scripts\migrate_phase*.py`
5. `Start-Service DSSystem`

---

## 定时任务（进程内 APScheduler，Asia/Shanghai）

| 时间 | 任务 | 说明 |
| --- | --- | --- |
| 02:00 | `daily_backup` | 生成 `backups/ds_backup_*.zip` |
| 03:00 | `purge_recycle_bin` | 清理超过 30 天的回收站批次 |
| 04:00 | `prune_backups` | 删除超过 30 天的备份 |
| 05:00 | `purge_audit_logs` | 归档并删除超过保留期的审计日志 |

`DISABLE_SCHEDULER=true` 可整体关闭（调试或多实例部署时必须关，否则备份会重复执行）。

## 审计日志保留与归档

审计表只增不减会持续膨胀。默认保留 **180 天**，超期记录先归档成
`backups/audit/audit_<时间戳>.csv.gz`，归档成功后才删除；**归档失败则一条都不删**。

```powershell
# 预览（默认，不删除）
.venv\Scripts\python.exe -m backend.scripts.audit_cli

# 真正执行
.venv\Scripts\python.exe -m backend.scripts.audit_cli --apply

# 临时改保留期（0 表示永不清理）
.venv\Scripts\python.exe -m backend.scripts.audit_cli --days 365 --apply
```

保留期由 `.env` 的 `AUDIT_RETENTION_DAYS` 控制。

## 健康检查阈值

`GET /api/auth/health` 除原有检查外新增三项：

| 字段 | 含义 | 环境变量 | 默认 |
| --- | --- | --- | --- |
| `disk_free` | 备份盘可用空间 | `HEALTH_MIN_DISK_GB` | 2 GB |
| `backup_age` | 最新备份年龄 | `HEALTH_MAX_BACKUP_AGE_HOURS` | 48 小时 |
| `audit_rows` | 审计表行数 | `HEALTH_MAX_AUDIT_ROWS` | 1,000,000 |

约定：`warn:` 开头表示"值得注意但不降级"（如首次部署还没有备份），其余非 `ok` 值均把
`status` 打成 `degraded`。

## 恢复演练（建议每次发版前做一次）

演练把备份恢复到一次性库 `ds_system_drill` / `ds_data_drill` 并核对行数，
**全程不碰业务库**，默认也不覆盖 `backend/uploads`：

```powershell
# 只看计划
pwsh -ExecutionPolicy Bypass -File deploy\drill_restore.ps1 -BackupZip "D:\...\backups\ds_backup_20261204_163557.zip" -DryRun

# 真正演练（结束自动删除演练库）
pwsh -ExecutionPolicy Bypass -File deploy\drill_restore.ps1 -BackupZip "D:\...\backups\ds_backup_20261204_163557.zip"

# 保留演练库以便排查
pwsh -ExecutionPolicy Bypass -File deploy\drill_restore.ps1 -BackupZip "..." -KeepDrillDatabases
```

脚本内置护栏：目标库名不是 `*_drill` 或等于 `ds_system` / `ds_data` 时直接报错退出。

> 生产恢复 `deploy\restore.ps1` 会 `DROP` 并重建业务库，务必在维护窗口内执行，
> 且先确认当天备份存在。
