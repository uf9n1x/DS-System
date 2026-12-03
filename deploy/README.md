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
