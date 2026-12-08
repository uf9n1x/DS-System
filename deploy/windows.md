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

## 15. 内网断网部署

适用于服务器不能访问外网、只能通过 U 盘或内网文件服务器拷贝安装包的场景。
核心原则：**联网机器准备全部安装包与构建产物，断网服务器只安装与导入**。

### 15.1 需要准备什么

在联网机器（Windows 10/11 或 Windows Server）上准备：

| 文件 | 来源 | 说明 |
| --- | --- | --- |
| `python-3.11.x-amd64.exe` | python.org | 安装时勾选 Add to PATH |
| `node-v22.x-x64.msi` | nodejs.org | 仅构建前端用，服务器可不装 |
| `mysql-8.0.x-winx64.zip` 或 MSI | MySQL 官网 | 服务器需安装 |
| `nssm-2.24.zip` | nssm.cc | 注册 Windows 服务 |
| `uv-x86_64-pc-windows-msvc.zip` | GitHub astral-sh/uv | 离线版 uv |
| `ds-system-offline.zip` | 本仓库打包 | 代码 + `frontend/dist` + Python wheel |
| `wheels/` | `uv pip download` 产物 | 必须含 `cryptography` |

如果服务器是 Windows Server Core（无桌面），优先使用 MSI 静默安装：

```powershell
msiexec /i python-3.11.9-amd64.exe /quiet InstallAllUsers=1 PrependPath=1
msiexec /i mysql-8.0.40-winx64.msi /quiet
```

### 15.2 联网机器：构建前端与下载依赖

在仓库根目录执行（PowerShell 7）：

```powershell
# 1. 构建前端（服务器不需要 Node.js）
cd frontend
npm ci
npm run build
cd ..
if (-not (Test-Path frontend\dist\index.html)) { throw "前端构建失败" }

# 2. 创建与目标服务器同版本的虚拟环境
uv venv --python 3.11
.\.venv\Scripts\Activate.ps1

# 3. 下载全部依赖为 wheel（含 cryptography）
New-Item -ItemType Directory -Force wheels | Out-Null
uv pip download -r requirements.txt -d wheels
uv pip download cryptography -d wheels

# 4. 记录版本，便于核对
uv pip freeze > wheels\requirements-frozen.txt
```

> `uv pip download` 需要联网。若公司网络有代理，先设置
> `$env:HTTPS_PROXY` / `$env:HTTP_PROXY`。
> 目标服务器若是 ARM64，必须下载与目标平台匹配的 wheel，不能直接用本机默认平台。

### 15.3 打包离线包

```powershell
$stage = "C:\Temp\ds-system-offline"
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Force $stage | Out-Null

# 代码（排除依赖与运行数据）
robocopy . $stage /E /XD .git .venv node_modules backend\uploads backups logs .pytest_cache `
  /XF *.pyc app.log backend.out.log backend.err.log

# 前端构建产物与 wheel
robocopy frontend\dist $stage\frontend\dist /E
robocopy wheels $stage\wheels /E

# 安装包
Copy-Item python-3.11.9-amd64.exe $stage\
Copy-Item node-v22.*-x64.msi $stage\ -ErrorAction SilentlyContinue
Copy-Item mysql-8.0.*-winx64.zip $stage\ -ErrorAction SilentlyContinue
Copy-Item nssm-2.24.zip $stage\
Copy-Item uv-x86_64-pc-windows-msvc.zip $stage\

Compress-Archive -Path "$stage\*" -DestinationPath C:\Temp\ds-system-offline.zip -Force
Get-Item C:\Temp\ds-system-offline.zip | Select-Object FullName, Length
```

### 15.4 断网服务器：安装组件

把 `ds-system-offline.zip` 拷贝到服务器，例如 `C:\Temp`，解压到 `C:\Apps\DS-System`。

```powershell
Expand-Archive C:\Temp\ds-system-offline.zip -DestinationPath C:\Apps\DS-System -Force
cd C:\Apps\DS-System
```

安装 Python（若未装）：

```powershell
Start-Process msiexec.exe -Wait -ArgumentList '/i', 'python-3.11.9-amd64.exe', '/quiet', 'InstallAllUsers=1', 'PrependPath=1'
python --version
```

安装 uv（解压即用）：

```powershell
Expand-Archive uv-x86_64-pc-windows-msvc.zip -DestinationPath C:\Tools\uv -Force
$env:Path = "C:\Tools\uv;" + $env:Path
uv --version
```

安装 MySQL 8（zip 版示例）：

```powershell
Expand-Archive mysql-8.0.40-winx64.zip -DestinationPath C:\Tools\MySQL -Force
$mysql = "C:\Tools\MySQL\mysql-8.0.40-winx64"
New-Item -ItemType Directory -Force "$mysql\data" | Out-Null
& "$mysql\bin\mysqld.exe" --initialize-insecure --basedir="$mysql" --datadir="$mysql\data"
& "$mysql\bin\mysqld.exe" --install MySQL80 --basedir="$mysql" --datadir="$mysql\data"
Start-Service MySQL80
& "$mysql\bin\mysql.exe" -uroot -e "ALTER USER 'root'@'localhost' IDENTIFIED BY '替换为强密码';"
```

安装 nssm：

```powershell
Expand-Archive nssm-2.24.zip -DestinationPath C:\Tools\nssm -Force
Copy-Item C:\Tools\nssm\nssm-2.24\win64\nssm.exe C:\Tools\nssm\nssm.exe
```

### 15.5 断网服务器：安装 Python 依赖

```powershell
cd C:\Apps\DS-System
uv venv --python 3.11 --offline
.\.venv\Scripts\Activate.ps1
uv pip install --no-index --find-links wheels -r requirements.txt
uv pip install --no-index --find-links wheels cryptography
python -c "import flask, pymysql, pandas, docx, pdfplumber; print('依赖 OK')"
```

如果报缺少某个包，说明联网机器下载时平台不匹配；回到 15.2 重新下载对应平台 wheel。

### 15.6 断网服务器：数据库与配置

```sql
CREATE DATABASE ds_system DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE ds_data   DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'ds_app'@'127.0.0.1' IDENTIFIED BY '替换为强密码';
GRANT ALL PRIVILEGES ON ds_system.* TO 'ds_app'@'127.0.0.1';
GRANT ALL PRIVILEGES ON ds_data.*   TO 'ds_app'@'127.0.0.1';
FLUSH PRIVILEGES;
```

```powershell
Copy-Item .env.example .env
notepad .env
```

必须确认：

- `MYSQLDUMP_PATH` 指向真实 `mysqldump.exe`（zip 版在 `C:\Tools\MySQL\...\bin`）
- `UPLOAD_FOLDER` 使用绝对路径，例如 `C:\Apps\DS-System\backend\uploads`
- `JWT_SECRET_KEY` / `SECRET_KEY` 已替换
- `ADMIN_INIT_PASSWORD` 已替换

初始化：

```powershell
.\.venv\Scripts\python.exe -m backend.scripts.init_db
```

### 15.7 断网服务器：注册服务与验证

```powershell
pwsh -ExecutionPolicy Bypass -File deploy\install_service.ps1 `
  -ProjectRoot "C:\Apps\DS-System" `
  -NssmPath "C:\Tools\nssm\nssm.exe" `
  -RunAsUser ".\ds_system"
```

若专用账号尚未创建：

```powershell
$pwd = Read-Host -AsSecureString "输入 ds_system 密码"
New-LocalUser -Name "ds_system" -Password $pwd -PasswordNeverExpires
icacls "C:\Apps\DS-System" /grant "ds_system:(OI)(CI)M"
```

验证：

```powershell
Get-Service DSSystem
curl.exe -s http://127.0.0.1:5001/api/auth/health
```

防火墙放行（按实际端口）：

```powershell
New-NetFirewallRule -DisplayName "DS-System 5001" -Direction Inbound `
  -Protocol TCP -LocalPort 5001 -Action Allow -Profile Private,Domain
```

### 15.8 断网升级

1. 联网机器重新 `npm ci && npm run build`、`uv pip download`；
2. 打包新的 `ds-system-offline.zip`；
3. 服务器先备份：`.\.venv\Scripts\python.exe -m backend.scripts.backup_cli`；
4. 停止服务：`Stop-Service DSSystem`；
5. 覆盖代码与 `frontend\dist`，保留 `.env`、`backend\uploads`、`backups`、`logs`；
6. `uv pip install --no-index --find-links wheels -r requirements.txt`；
7. `Start-Service DSSystem`，检查健康检查。

### 15.9 断网环境常见问题

| 现象 | 处理 |
| --- | --- |
| `uv pip install` 找不到包 | 确认 `--find-links wheels` 路径；确认 wheel 平台与 Python 版本匹配 |
| `No module named cryptography` | 单独安装 `cryptography` wheel |
| 服务启动即退出 | 看 `backend.err.log`；确认 `.env` 与 `MYSQLDUMP_PATH` |
| 前端 404 | 确认 `frontend\dist\index.html` 已随包拷贝 |
| nssm 启动失败 | `nssm edit DSSystem` 核对 Python 路径与工作目录 |
| MySQL 无法启动 | 检查 `my.ini` 的 `basedir`/`datadir` 与数据目录权限 |
