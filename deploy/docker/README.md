# DS-System Docker 部署手册

适用于内网服务器、演示环境与快速试用。应用与 MySQL 各一个容器，
MySQL 不映射宿主机 3306，避免与服务器上已有数据库冲突。

本文覆盖两种场景：

- **联网部署**：服务器可以访问 Docker Hub / 镜像仓库；
- **断网部署**：服务器完全离线，先在联网机器导出镜像，再离线导入。

> 标准目录是「完整仓库 + `deploy/docker`」。仓库根目录的 `Dockerfile`
> 构建上下文需要 `frontend/dist`，所以**离线前必须先在联网机器构建前端**。

## 1. 目录约定

```text
DS-System/                      # 仓库根目录
├── backend/
├── frontend/
│   └── dist/                   # 必须存在（npm run build 产物）
├── requirements.txt
└── deploy/docker/
    ├── docker-compose.yml
    ├── docker-compose.offline.yml
    ├── Dockerfile
    ├── .env.example
    ├── init/
    │   ├── 00_app_user.sh
    │   └── 10_demo.sql         # 可选：演示库导出，不提交仓库
    ├── uploads/                # 运行时生成，宿主机可直接备份
    ├── backups/                # 运行时生成
    └── logs/                   # 运行时生成
```

`init/*.sql` 只在 MySQL 数据卷为空时执行一次。演示库导出文件请勿提交仓库。

文档插图存放在 `uploads/documents/<id>/images/`，随 `uploads/` 整个目录一起备份。

## 2. 联网部署（推荐）

### 2.1 前置条件

| 组件 | 要求 |
| --- | --- |
| Docker Engine | 20.10+（推荐 24+） |
| Docker Compose | v2（`docker compose` 子命令） |
| 架构 | `linux/amd64` 或 `linux/arm64`，与镜像架构一致 |
| 磁盘 | 至少 5 GB 可用 |
| 端口 | 5010 未被占用 |

验证：

```bash
docker --version
docker compose version
ss -ltn | grep 5010 || echo "5010 可用"
```

### 2.2 构建前端

```bash
cd DS-System/frontend
npm ci
npm run build
cd ..
test -f frontend/dist/index.html && echo "前端构建完成"
```

### 2.3 配置环境变量

```bash
cd deploy/docker
cp .env.example .env
chmod 600 .env
```

至少修改：

```env
MYSQL_ROOT_PASSWORD=强随机密码
DB_PASSWORD=强随机密码
JWT_SECRET_KEY=openssl rand -hex 32 的输出
SECRET_KEY=openssl rand -hex 32 的输出
ADMIN_INIT_PASSWORD=首次管理员密码
```

生成密钥：

```bash
openssl rand -hex 32
```

> `.env` 权限必须 600，且不得提交仓库。

### 2.4 启动

```bash
cd deploy/docker
docker compose up -d --build
docker compose ps
```

首次启动会自动创建演示库、执行 `init/*.sql`，MySQL 初始化通常需要 1–3 分钟。
`app` 会等待 MySQL 健康后再启动。

### 2.5 验证

```bash
curl -fsS http://127.0.0.1:5010/api/auth/health
```

期望 `status` 为 `healthy`。首次部署 `backup_age` 为 `warn:` 属正常。

浏览器访问：

```text
http://<服务器IP>:5010
```

## 3. 断网部署（离线镜像）

核心思路：在**联网机器**上构建应用镜像、导出镜像 tar，再拷贝到断网服务器导入。
离线服务器不需要 Node.js，也不需要访问任何软件源。

### 3.1 联网机器准备

联网机器要求：

- 已安装 Docker；
- 操作系统架构与目标服务器一致（常见 `linux/amd64`）；
- 能访问 Docker Hub；
- 已安装 Node.js 20+。

在联网机器上执行：

```bash
cd DS-System/frontend
npm ci
npm run build
cd ../..

# 1. 构建应用镜像（注意最后是仓库根目录）
docker build -t ds-system-demo-app:1.0.0 -f deploy/docker/Dockerfile .

# 2. 拉取 MySQL 镜像
docker pull mysql:8.0

# 3. 导出两个镜像
docker save -o ds-system-images.tar ds-system-demo-app:1.0.0 mysql:8.0
gzip -9 ds-system-images.tar
ls -lh ds-system-images.tar.gz
```

如果联网机器是 Apple Silicon / ARM，而目标是 x86 服务器，必须显式构建目标架构：

```bash
docker build --platform linux/amd64 \
  -t ds-system-demo-app:1.0.0 \
  -f deploy/docker/Dockerfile .
docker pull --platform linux/amd64 mysql:8.0
```

### 3.2 打包离线部署包

在仓库根目录执行：

```bash
tar -czf ds-system-offline.tar.gz \
  --exclude=.git \
  --exclude=.venv \
  --exclude=node_modules \
  --exclude=frontend/node_modules \
  --exclude=backend/uploads \
  --exclude=backups \
  --exclude=logs \
  --exclude=deploy/docker/uploads \
  --exclude=deploy/docker/backups \
  --exclude=deploy/docker/logs \
  .
```

如果要把演示数据一起带走，额外准备：

```text
deploy/docker/init/10_demo.sql      # 演示库导出（可选）
deploy/docker/uploads/              # 演示上传文件（可选）
```

演示库导出注意：Windows 导出的 `stored_name` 含反斜杠，Linux 上需转为 `/`，
否则文档和附件会 404。

### 3.3 断网服务器导入

把 `ds-system-offline.tar.gz` 与 `ds-system-images.tar.gz` 拷贝到服务器，例如
`/home/youhebuke/`。

```bash
sudo mkdir -p /opt/ds-system
sudo tar -xzf /home/youhebuke/ds-system-offline.tar.gz \
  -C /opt/ds-system --strip-components=1

gunzip -c /home/youhebuke/ds-system-images.tar.gz | docker load
docker images | grep -E "ds-system-demo-app|mysql"
```

确认两个镜像都存在后再启动：

```bash
cd /opt/ds-system/deploy/docker
cp .env.example .env
chmod 600 .env
# 编辑 .env，替换所有 CHANGE_ME

docker compose -f docker-compose.yml -f docker-compose.offline.yml up -d --no-build
docker compose ps
```

`--no-build` 与 `pull_policy: never` 保证 Compose 不会尝试联网。

### 3.4 离线环境常见问题

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `pull access denied` | 镜像没导入或名字不一致 | `docker images` 核对 `ds-system-demo-app:1.0.0`、`mysql:8.0` |
| `exec format error` | 镜像架构与服务器不一致 | 在联网机器用 `--platform linux/amd64` 重新构建 |
| 构建时报缺少 `frontend/dist` | 未构建前端 | 联网机器执行 `npm ci && npm run build` |
| MySQL 一直 unhealthy | 首次初始化耗时 | 看 `docker logs ds-system-demo-mysql`，等待 1–3 分钟 |
| 文档/附件 404 | 上传文件未导入或路径是反斜杠 | 导入 `uploads/`，并转换 SQL 路径分隔符 |

## 4. 访问与账号

```text
http://<服务器局域网IP>:5010
```

管理员账号来自数据库中的 `admin` 用户。演示库默认账号以实际导出数据为准；
正式环境首次部署请用 `init_db` 创建管理员并立即改密。

## 5. 常用运维

```bash
cd deploy/docker

# 状态
docker compose ps

# 日志
docker compose logs -f --tail=200 app
docker compose logs -f --tail=200 mysql

# 重启应用
docker compose restart app

# 更新代码后重建
docker compose up -d --build app

# 停止但保留数据
docker compose down

# 停止并删除 MySQL 数据卷（彻底清空）
docker compose down -v
```

> `down -v` 会删除 `mysql_data` 卷；`uploads/`、`backups/`、`logs/` 是宿主机目录，
> 需要时单独清理。

## 6. 数据、备份与恢复

| 内容 | 位置 |
| --- | --- |
| MySQL 数据 | Docker 卷 `ds-system-demo_mysql_data` |
| 上传文件 | 宿主机 `deploy/docker/uploads` |
| 备份 | 宿主机 `deploy/docker/backups` |
| 日志 | 宿主机 `deploy/docker/logs` |

应用内置每日 02:00 备份，备份写入 `./backups`。手动触发：

```bash
docker compose exec app python -c \
  "from backend.app import create_app; from backend.services.backup import create_backup; \
   app=create_app({'DISABLE_SCHEDULER': True}); \
   ctx=app.app_context(); ctx.push(); print(create_backup())"
```

恢复原则：

1. 先停应用：`docker compose stop app`；
2. 备份 zip 解压，先在临时库验证 SQL 可导入；
3. 再导入正式库、恢复 `uploads/`；
4. 启动应用并检查健康检查。

## 7. 安全边界

- 仅内网使用，不要把 5010 直接暴露到公网；需要公网访问时加 HTTPS 与访问控制。
- MySQL 不映射宿主机端口，只在 Docker 内部网络监听。
- `.env` 权限 600，禁止提交仓库。
- 演示账号与正式账号隔离；试用结束可直接 `docker compose down -v` 销毁。
- 离线镜像包含应用代码，按内部资产保管，不要外传。

## 8. 在 Windows 上使用 Docker

Windows 10/11 可安装 Docker Desktop（WSL2 后端）。命令与 Linux 基本一致：

```powershell
cd DS-System\frontend
npm ci
npm run build
cd ..

docker build -t ds-system-demo-app:1.0.0 -f deploy\docker\Dockerfile .
docker pull mysql:8.0
docker save -o ds-system-images.tar ds-system-demo-app:1.0.0 mysql:8.0
```

离线导入：

```powershell
docker load -i ds-system-images.tar
cd deploy\docker
Copy-Item .env.example .env
notepad .env
docker compose -f docker-compose.yml -f docker-compose.offline.yml up -d --no-build
```

注意：

- Docker Desktop 默认使用 Linux 容器；确认 `docker info` 中 `OSType` 为 `linux`。
- Windows 上 `docker save` 的镜像架构默认是 `linux/amd64`，与常见 Linux 服务器一致。
- 仓库文件换行符不影响容器运行；但 `init/*.sh` 必须是 LF，否则容器内会报
  `no such file or directory`。可在 Git 中设置 `core.autocrlf=false` 后重新检出。
