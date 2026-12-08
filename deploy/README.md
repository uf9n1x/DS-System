# DS-System 部署与运维总览

本目录是部署入口，按场景选择：

| 场景 | 文档 | 适用 |
| --- | --- | --- |
| Docker 一键部署 | `deploy/docker/README.md` | 推荐；演示、试用、快速上线 |
| Windows 原生部署 | `deploy/windows.md` | 已有 Windows 服务器与 MySQL |
| Linux 原生部署 | `deploy/linux.md` | systemd + Nginx + 本机 MySQL |
| 内网断网环境 | 三份文档的「离线 / 断网部署」章节 | 服务器不能访问外网 |

## 零、三种部署方式怎么选

| 方式 | 优点 | 代价 | 建议 |
| --- | --- | --- | --- |
| Docker Compose | 免配 Python/Node/MySQL 环境，一条命令启动，环境一致 | 需要 Docker；镜像需随包分发 | 首选，尤其演示与试用 |
| Windows 原生 | 不依赖 Docker；贴近传统 Windows 运维 | 需装 Python/Node/MySQL/nssm | 服务器已有 MySQL 且运维熟悉 Windows |
| Linux 原生 | 资源占用低，systemd 托管，Nginx 灵活 | 组件多，升级需重建前端 | 长期生产、有 Linux 运维 |

三种方式共用同一套数据库结构与备份格式，后续可迁移。

## 一、部署形态

Docker 方式：

```text
浏览器
  │  http://服务器IP:5010
  ▼
Docker: ds-system-demo-app（waitress + Flask + frontend/dist）
  ├── /data/uploads     → 宿主机 deploy/docker/uploads
  ├── /app/backups      → 宿主机 deploy/docker/backups
  └── /app/logs         → 宿主机 deploy/docker/logs
        │
        ▼
Docker: ds-system-demo-mysql（仅容器网络，不占宿主机 3306）
```

原生方式：

```text
浏览器
  │  HTTP/HTTPS
  ▼
Nginx（推荐；也可直接访问 waitress）
  │  127.0.0.1:5001
  ▼
waitress + Flask
  ├── frontend/dist       静态前端
  ├── /api/*              REST API
  ├── backend/uploads/    上传文件
  └── APScheduler         备份/回收站/审计归档
        │
        ▼
MySQL 8（ds_system + ds_data）
```

适用规模：50 人以内、单机内网部署。多实例部署时必须只让一个实例运行 APScheduler，
否则备份任务会重复执行；当前版本需自定义启动入口传入 `DISABLE_SCHEDULER=True`，
没有独立的环境变量开关。

## 二、共同前提

| 组件 | 要求 |
| --- | --- |
| Python | 3.11 |
| Node.js | 20 LTS+（推荐 22 LTS） |
| MySQL | 8.0，业务账号可对 `ds_system` / `ds_data` 建表、改表、导出 |
| 磁盘 | 至少预留「当前数据量 × 3」的空间给数据库、备份与上传 |
| 时间 | 服务器时区建议 `Asia/Shanghai`；调度器固定按 `Asia/Shanghai` 执行 |

## 三、必须配置的环境变量

复制 `.env.example` 为 `.env`，至少修改：

| 变量 | 说明 |
| --- | --- |
| `DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT` | MySQL 连接 |
| `DB_NAME` / `DATASHARE_DB_NAME` | 系统库 / 物理表库 |
| `JWT_SECRET_KEY` / `SECRET_KEY` | 生产强随机密钥 |
| `UPLOAD_FOLDER` | 上传目录绝对路径（Linux 推荐 `/var/lib/ds-system/uploads`） |
| `MAX_CONTENT_LENGTH` | 单文件上限（MB），需与 Nginx 同步 |
| `APP_HOST` / `APP_PORT` / `WAITRESS_THREADS` | waitress 监听 |
| `MYSQLDUMP_PATH` | `mysqldump` 可执行文件路径 |
| `ADMIN_INIT_USERNAME` / `ADMIN_INIT_PASSWORD` | 首次初始化管理员 |

生成强随机密钥：

```powershell
# PowerShell
-join ((48..57) + (65..90) + (97..122) | Get-Random -Count 48 | ForEach-Object { [char]$_ })
```

```bash
# Linux
openssl rand -hex 32
```

## 四、首次初始化（通用）

> Docker 方式不需要手工建库、装依赖、跑 `init_db`：容器首次启动会自动建库并执行
> `deploy/docker/init/*.sql`。下面的步骤仅用于 Windows / Linux 原生部署。

```bash
# 1. 建库（MySQL）
CREATE DATABASE ds_system DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE ds_data   DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

# 2. 安装依赖 + 构建前端
uv venv --python 3.11
uv pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..

# 3. 初始化表与管理员
.venv/bin/python -m backend.scripts.init_db       # Linux
.\.venv\Scripts\python.exe -m backend.scripts.init_db  # Windows
```

初始化后访问 `/api/auth/health`，`status` 应为 `healthy`。
首次部署尚无备份时 `backup_age` 会是 `warn:`，不会让服务降级。

## 四之二、内网断网部署总览

断网环境的核心原则：**联网机器准备、离线服务器只导入**。

| 方式 | 联网机器准备 | 离线服务器导入 |
| --- | --- | --- |
| Docker | 构建前端、`docker build`、`docker pull mysql:8.0`、`docker save` | `docker load`、`up -d --no-build` |
| Windows 原生 | 下载 Python/Node/MySQL/nssm/uv 安装包，`npm ci && npm run build`，`uv pip download` 依赖 | 离线安装组件、`uv pip install --no-index`、启动 nssm 服务 |
| Linux 原生 | 下载 `.deb`/`.rpm` 与 Node/Python 离线包，构建前端与 wheel 包 | `dpkg -i`/`rpm -i`、`uv pip install --no-index`、systemd 启动 |

详细命令见：

- Docker：`deploy/docker/README.md` 的「3. 断网部署（离线镜像）」
- Windows：`deploy/windows.md` 的「15. 内网断网部署」
- Linux：`deploy/linux.md` 的「15. 内网断网部署」

通用检查清单：

- [ ] 联网机器与离线服务器的 CPU 架构一致（常见 `linux/amd64`）
- [ ] 前端 `frontend/dist` 已在联网机器构建
- [ ] Python 依赖已离线下载（含 `cryptography`）
- [ ] MySQL 8 安装包/镜像与目标系统匹配
- [ ] 离线包包含 `.env.example`、部署脚本与备份脚本
- [ ] 离线服务器时间、时区、磁盘空间已确认
- [ ] 导入后健康检查 `status=healthy`

## 五、定时任务与备份

默认由应用进程内的 APScheduler 执行：

| 时间 | 任务 |
| --- | --- |
| 02:00 | 每日备份（数据库 + 上传目录） |
| 03:00 | 清理 30 天前回收站 |
| 04:00 | 清理 30 天前备份 |
| 05:00 | 归档并清理超期审计日志 |

备份文件：`backups/ds_backup_YYYYMMDD_HHMMSS.zip`，内含：

- `ds_system.sql`
- `ds_data.sql`
- `uploads/...`

选择一种调度方式即可：

- 单实例：使用内置 APScheduler；
- 关闭调度器：用 Windows 任务计划 / Linux cron 调用 `python -m backend.scripts.backup_cli`。

手动备份：

```bash
.venv/bin/python -m backend.scripts.backup_cli
```

## 六、恢复与演练

恢复会覆盖业务库与上传目录，必须在维护窗口执行：

1. 停止应用服务；
2. 确认备份 zip 完整；
3. 将 `ds_system.sql` / `ds_data.sql` 导入临时库先核对；
4. 再恢复业务库；
5. 恢复 `uploads/`；
6. 启动服务并检查 `/api/auth/health`。

Windows 脚本：

```powershell
# 演练：只恢复到 ds_system_drill / ds_data_drill
pwsh -ExecutionPolicy Bypass -File deploy\drill_restore.ps1 `
  -BackupZip "D:\backups\ds_backup_20261208_020000.zip"

# 生产恢复（会 DROP 业务库）
pwsh -ExecutionPolicy Bypass -File deploy\restore.ps1 `
  -BackupZip "D:\backups\ds_backup_20261208_020000.zip"
```

Linux 恢复命令见 `deploy/linux.md` 的「恢复与演练」章节。

## 七、健康检查

```bash
curl -s http://127.0.0.1:5001/api/auth/health
```

关键字段：

| 字段 | 含义 |
| --- | --- |
| `db` | 数据库连通 |
| `tables` | 必需表齐全 |
| `legacy_tables` | 旧表残留（必须为空） |
| `uploads` / `backups` | 目录可写 |
| `mysqldump` | 备份工具存在 |
| `disk_free` | 备份盘空间 |
| `backup_age` | 最新备份年龄 |
| `audit_rows` | 审计表体量 |

`status=healthy` 返回 200；`degraded` 返回 503。`warnings` 里的
`backup_age` / `disk_free` / `audit_rows` 属于运维待办，不会单独打死探活。

## 八、审计日志保留与归档

审计表默认保留 **180 天**，由 `AUDIT_RETENTION_DAYS` 控制。超期记录会先归档为
`backups/audit/audit_<时间戳>.csv.gz`，归档成功后才删除；归档失败则一条都不删。

```bash
# 预览（默认，不删除）
python -m backend.scripts.audit_cli

# 真正执行
python -m backend.scripts.audit_cli --apply

# 临时改保留期（0 表示永不清理）
python -m backend.scripts.audit_cli --days 365 --apply
```

Windows 使用 `.venv\Scripts\python.exe -m backend.scripts.audit_cli`，
Linux 使用 `.venv/bin/python -m backend.scripts.audit_cli`。

## 九、升级与回滚

标准升级：

```bash
# 1. 先备份
python -m backend.scripts.backup_cli

# 2. 拉取代码（或替换发布包）
git pull

# 3. 更新依赖与构建
uv pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..

# 4. 如计划文档要求，执行对应迁移脚本
# 5. 重启服务
```

回滚：

1. 停止服务；
2. `git checkout <上一个可用提交>`；
3. 重新 `npm ci && npm run build`；
4. 如数据库结构已变更，按计划文档回退或从备份恢复；
5. 启动并验证健康检查。

## 十、目录与权限

| 路径 | 用途 | 是否提交 |
| --- | --- | --- |
| `.env` | 真实配置 | 否 |
| `backend/uploads/` | 用户上传文件 | 否 |
| `backups/` | 备份 zip | 否 |
| `logs/` | 应用日志 | 否 |
| `frontend/dist/` | 前端构建产物 | 否 |
| `.venv/`、`node_modules/` | 依赖 | 否 |

生产服务账号只应拥有项目目录、上传目录、备份目录与日志目录的读写权限，
不要使用 Administrator / root 运行应用。

## 十一、部署检查清单

- [ ] `.env` 中所有示例密码与密钥已替换
- [ ] MySQL 仅监听 127.0.0.1 或内网地址
- [ ] `ds_system` / `ds_data` 已创建，字符集 `utf8mb4`
- [ ] `init_db` 成功，管理员可登录且已改密
- [ ] `frontend/dist` 已构建
- [ ] `MYSQLDUMP_PATH` 指向真实可执行文件
- [ ] 上传目录、备份目录、日志目录可写
- [ ] 健康检查 `status=healthy`
- [ ] 备份任务已执行过至少一次
- [ ] 恢复演练通过（至少恢复到 `_drill` 临时库）
- [ ] 防火墙只开放 80/443（或内网约定端口）
