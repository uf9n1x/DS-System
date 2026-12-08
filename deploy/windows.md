# Windows 生产部署手册

适用于 Windows 10/11、Windows Server 2019/2022。以 `C:\Apps\DS-System` 为例，
请按实际路径替换。

## 1. 部署拓扑

```text
浏览器
  │  http://服务器IP
  ▼
Nginx for Windows（可选）
  │  127.0.0.1:5001
  ▼
nssm 服务 DSSystem → waitress + Flask
  ├── frontend/dist
  ├── backend/uploads
  └── APScheduler
        │
        ▼
MySQL 8.0（127.0.0.1:3306）
```

不装 Nginx 时可直接访问 `http://服务器IP:5001`，适合 50 人以内内网使用。

## 2. 前置软件

| 软件 | 版本 | 说明 |
| --- | --- | --- |
| PowerShell | 7.x | 所有命令用 `pwsh` 执行 |
| Python | 3.11.x | 安装时勾选 Add to PATH |
| Node.js | 20 LTS+ | 推荐 22 LTS |
| MySQL | 8.0.x | 只监听 127.0.0.1 |
| Git | 最新 | 拉取代码或更新版本 |
| nssm | 2.24 | 注册 Windows 服务 |
| uv | 最新 | Python 依赖管理 |
| Nginx | 可选 | 80/443 入口、TLS |

验证：

```powershell
python --version
node --version
npm --version
mysql --version
pwsh --version
```

## 3. 目录与账号

### 3.1 创建目录

```powershell
New-Item -ItemType Directory -Force C:\Apps\DS-System | Out-Null
New-Item -ItemType Directory -Force C:\Apps\DS-System\backups | Out-Null
New-Item -ItemType Directory -Force C:\Apps\DS-System\logs | Out-Null
New-Item -ItemType Directory -Force C:\Apps\DS-System\backend\uploads | Out-Null
```

### 3.2 创建专用服务账号

不要用 Administrator 运行应用。

```powershell
$password = Read-Host -AsSecureString "输入 ds_system 账号密码"
New-LocalUser -Name "ds_system" -Password $password -PasswordNeverExpires -Description "DS-System service account"
```

授予项目目录修改权限：

```powershell
icacls "C:\Apps\DS-System" /grant "ds_system:(OI)(CI)M"
```

如果使用远程 MySQL，确保该账号能访问网络；本地 MySQL 无需额外权限。

## 4. 准备 MySQL

```sql
CREATE DATABASE ds_system DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE ds_data   DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER 'ds_app'@'127.0.0.1' IDENTIFIED BY '替换为强密码';
GRANT ALL PRIVILEGES ON ds_system.* TO 'ds_app'@'127.0.0.1';
GRANT ALL PRIVILEGES ON ds_data.*   TO 'ds_app'@'127.0.0.1';
FLUSH PRIVILEGES;
```

确认 `my.ini` 中：

```ini
bind-address=127.0.0.1
character-set-server=utf8mb4
collation-server=utf8mb4_unicode_ci
```

修改后重启 MySQL 服务。

## 5. 获取代码与安装依赖

```powershell
cd C:\Apps\DS-System
git clone <仓库地址> .
```

### 5.1 Python

```powershell
uv venv --python 3.11
.\.venv\Scripts\Activate.ps1
uv pip install -r requirements.txt
```

如连接 MySQL 8 报 `cryptography package is required`：

```powershell
uv pip install cryptography
```

### 5.2 前端

```powershell
cd frontend
npm ci
npm run build
cd ..
```

`frontend/dist` 由 Flask 直接托管，生产环境不需要运行 Vite。

## 6. 配置 .env

```powershell
Copy-Item .env.example .env
notepad .env
```

Windows 示例：

```env
DB_USER=ds_app
DB_PASSWORD=替换为强密码
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=ds_system
DATASHARE_DB_NAME=ds_data
DATASHARE_DB_BIND=data

JWT_SECRET_KEY=替换为48位以上随机串
JWT_ACCESS_TOKEN_EXPIRES=3600
SECRET_KEY=替换为48位以上随机串

APP_HOST=127.0.0.1
APP_PORT=5001
WAITRESS_THREADS=8

UPLOAD_FOLDER=C:\Apps\DS-System\backend\uploads
MAX_CONTENT_LENGTH=100
MYSQLDUMP_PATH=C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe

ADMIN_INIT_USERNAME=admin
ADMIN_INIT_PASSWORD=替换为首次管理员密码
DEBUG=False
```

设置文件权限：

```powershell
icacls "C:\Apps\DS-System\.env" /inheritance:r
icacls "C:\Apps\DS-System\.env" /grant:r "Administrators:F" "ds_system:R"
```

生成强随机密钥：

```powershell
-join ((48..57) + (65..90) + (97..122) | Get-Random -Count 48 | ForEach-Object { [char]$_ })
```

## 7. 初始化数据库

```powershell
.\.venv\Scripts\python.exe -m backend.scripts.init_db
```

初始化内容：

- 创建 `ds_system` / `ds_data`（若不存在）
- 创建 ORM 表
- 创建管理员（仅当没有任何管理员时）

首次登录会强制修改密码。

## 8. 先手工启动验证

```powershell
.\.venv\Scripts\python.exe -m backend.scripts.run_waitress
```

另开终端：

```powershell
Invoke-RestMethod http://127.0.0.1:5001/api/auth/health | ConvertTo-Json -Depth 5
```

确认 `status = healthy`。首次部署 `backup_age` 可能是 `warn:`，属正常。
验证后 `Ctrl+C` 停止手工进程。

## 9. 注册 Windows 服务

### 9.1 安装 nssm

将 `nssm.exe` 放到 `C:\Tools\nssm\nssm.exe`，或安装时传 `-NssmPath`。

### 9.2 注册服务

```powershell
pwsh -ExecutionPolicy Bypass -File deploy\install_service.ps1 `
  -ServiceName DSSystem `
  -ProjectRoot "C:\Apps\DS-System" `
  -NssmPath "C:\Tools\nssm\nssm.exe" `
  -RunAsUser ".\ds_system"
```

脚本会：

- 校验 `.venv\Scripts\python.exe` 与 `backend\scripts\run_waitress.py`
- 设置工作目录、stdout/stderr、日志轮转、自动重启
- 以 `.\ds_system` 账号运行（交互输入密码）
- 启动服务

仅本机调试可加 `-SkipAccount`（以 LocalSystem 运行，不推荐生产）。

### 9.3 验证服务

```powershell
Get-Service DSSystem
Invoke-RestMethod http://127.0.0.1:5001/api/auth/health | ConvertTo-Json -Depth 5
```

服务日志：

- `backend.out.log`
- `backend.err.log`
- `logs\app.log`（按天轮转，保留 30 天）

## 10. 防火墙与访问入口

### 10.1 直接访问 waitress

```powershell
New-NetFirewallRule -DisplayName "DS-System 5001" -Direction Inbound `
  -Protocol TCP -LocalPort 5001 -Action Allow
```

访问 `http://服务器IP:5001`。

### 10.2 使用 Nginx（推荐）

`nginx.conf` 的 `server` 段示例：

```nginx
server {
    listen 80;
    server_name ds.example.lan;

    client_max_body_size 100m;

    location / {
        proxy_pass http://127.0.0.1:5001;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
```

然后只开放 80/443，关闭 5001 的外部访问。HTTPS 可用内部 CA 证书或
`win-acme` 申请证书。

## 11. 备份与定时任务

应用内置 APScheduler 已包含：

| 时间 | 任务 |
| --- | --- |
| 02:00 | 每日备份 |
| 03:00 | 清理 30 天前回收站 |
| 04:00 | 清理 30 天前备份 |
| 05:00 | 审计归档 |

**默认不需要再注册 `backup_task.ps1`，否则会与内置任务重复备份。**

`backup_task.ps1` 仅用于“关闭了应用内调度器、改用 Windows 任务计划”的场景
（需自定义启动入口向 `create_app` 传 `DISABLE_SCHEDULER=True`）：

```powershell
pwsh -ExecutionPolicy Bypass -File deploy\backup_task.ps1 -ProjectRoot "C:\Apps\DS-System" -RunAt "02:00"
```

手动备份：

```powershell
.\.venv\Scripts\python.exe -m backend.scripts.backup_cli
```

备份产物：`C:\Apps\DS-System\backups\ds_backup_*.zip`，包含
`ds_system.sql`、`ds_data.sql`、`uploads/`。

> 建议把 `backups` 目录同步到另一块磁盘或 NAS；本机备份无法防磁盘损坏。

## 12. 恢复与演练

### 12.1 恢复演练（先做）

```powershell
pwsh -ExecutionPolicy Bypass -File deploy\drill_restore.ps1 `
  -BackupZip "C:\Apps\DS-System\backups\ds_backup_20261208_020000.zip"
```

演练恢复到 `ds_system_drill` / `ds_data_drill`，核对行数后自动删除；
默认不覆盖上传目录。保留演练库排查：

```powershell
... -KeepDrillDatabases
```

### 12.2 生产恢复

> 会 DROP 并重建 `ds_system` / `ds_data`，必须在维护窗口执行。

```powershell
Stop-Service DSSystem
pwsh -ExecutionPolicy Bypass -File deploy\restore.ps1 `
  -BackupZip "C:\Apps\DS-System\backups\ds_backup_20261208_020000.zip" `
  -ProjectRoot "C:\Apps\DS-System" `
  -MysqlPath "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" `
  -DbUser ds_app -DbPassword "数据库密码"
Start-Service DSSystem
```

恢复后检查：

```powershell
Invoke-RestMethod http://127.0.0.1:5001/api/auth/health | ConvertTo-Json -Depth 5
```

并只读核对：

```sql
SELECT COUNT(*) FROM ds_system.users;
SELECT COUNT(*) FROM ds_system.nodes;
SELECT COUNT(*) FROM ds_system.table_meta;
```

## 13. 升级

```powershell
Stop-Service DSSystem
.\.venv\Scripts\python.exe -m backend.scripts.backup_cli

git pull
.\.venv\Scripts\Activate.ps1
uv pip install -r requirements.txt
cd frontend; npm ci; npm run build; cd ..

Start-Service DSSystem
```

如计划文档要求执行迁移脚本，在 `Start-Service` 前执行对应
`backend\scripts\migrate_*.py`。

## 14. 常见问题

| 现象 | 处理 |
| --- | --- |
| 服务启动即退出 | 查看 `backend.err.log`；确认 `.env`、Python 路径、MySQL |
| 健康检查 503 | 看 `checks`：`db`、`tables`、`mysqldump`、目录可写 |
| 备份失败 | `MYSQLDUMP_PATH` 是否为真实路径；账号是否有导出权限 |
| 上传 413 | 同时调整 `.env MAX_CONTENT_LENGTH` 与 Nginx `client_max_body_size` |
| 服务账号无法写文件 | `icacls` 给项目、uploads、backups、logs 授予 Modify |
| 端口占用 | `Get-NetTCPConnection -LocalPort 5001` 找到占用进程 |
| 页面 404 / API 404 | 确认 `frontend/dist` 已构建；Nginx 反代路径为 `/api` |
