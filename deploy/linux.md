# Linux 生产部署手册

适用于 Ubuntu 22.04/24.04、Debian 12；文末附 RHEL/Rocky 差异。
以 `/opt/ds-system` 为应用目录、`dssystem` 为运行账号。

## 1. 部署拓扑

```text
浏览器
  │  http://服务器IP
  ▼
Nginx :80/:443
  │  127.0.0.1:5001
  ▼
systemd: ds-system → waitress + Flask
  ├── /opt/ds-system/frontend/dist
  ├── /var/lib/ds-system/uploads
  ├── /opt/ds-system/backups
  ├── /opt/ds-system/logs
  └── APScheduler
        │
        ▼
MySQL 8（127.0.0.1:3306）
```

## 2. 安装系统依赖

```bash
sudo apt update
sudo apt install -y \
  curl git unzip nginx mysql-server \
  build-essential ca-certificates
```

Node.js 22 LTS（NodeSource）：

```bash
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs
node --version
npm --version
```

安装 uv：

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
sudo install -m 0755 "$HOME/.local/bin/uv" /usr/local/bin/uv
uv --version
```

## 3. 创建运行账号与目录

```bash
sudo useradd --system --home /opt/ds-system --shell /usr/sbin/nologin dssystem

sudo mkdir -p /opt/ds-system
sudo mkdir -p /var/lib/ds-system/uploads
sudo mkdir -p /opt/ds-system/backups
sudo mkdir -p /opt/ds-system/logs

sudo chown -R dssystem:dssystem /opt/ds-system /var/lib/ds-system
sudo chmod 750 /opt/ds-system /var/lib/ds-system /var/lib/ds-system/uploads
```

> 备份目录固定为 `<项目根>/backups`；日志目录固定为 `<项目根>/logs`。
> 如需把备份放到独立磁盘，可用挂载点或软链接指向 `/var/backups/ds-system`，
> 并保证 `dssystem` 有写权限。

## 4. 准备 MySQL

```bash
sudo mysql_secure_installation
sudo mysql
```

```sql
CREATE DATABASE ds_system DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE ds_data   DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER 'ds_app'@'127.0.0.1' IDENTIFIED BY '替换为强密码';
GRANT ALL PRIVILEGES ON ds_system.* TO 'ds_app'@'127.0.0.1';
GRANT ALL PRIVILEGES ON ds_data.*   TO 'ds_app'@'127.0.0.1';
FLUSH PRIVILEGES;
```

确认 MySQL 只监听本机：

```bash
sudo ss -lntp | grep 3306
```

应为 `127.0.0.1:3306`。若为 `0.0.0.0:3306`，修改
`/etc/mysql/mysql.conf.d/mysqld.cnf`：

```ini
bind-address = 127.0.0.1
```

然后 `sudo systemctl restart mysql`。

## 5. 部署代码

```bash
sudo git clone <仓库地址> /opt/ds-system
sudo chown -R dssystem:dssystem /opt/ds-system
```

### 5.1 Python 依赖

```bash
cd /opt/ds-system
sudo -u dssystem HOME=/opt/ds-system uv venv --python 3.11
sudo -u dssystem HOME=/opt/ds-system uv pip install -r requirements.txt
```

> 若 MySQL 8 报 `cryptography package is required`：
> `sudo -u dssystem HOME=/opt/ds-system uv pip install cryptography`

### 5.2 前端构建

```bash
cd /opt/ds-system/frontend
sudo npm ci
sudo npm run build
sudo chown -R dssystem:dssystem /opt/ds-system/frontend/dist /opt/ds-system/frontend/node_modules
```

生产环境不需要运行 Vite；`frontend/dist` 由 Flask 托管。

## 6. 配置环境变量

```bash
sudo cp /opt/ds-system/deploy/linux/ds-system.env.example /opt/ds-system/.env
sudo nano /opt/ds-system/.env
```

至少修改：

```env
DB_USER=ds_app
DB_PASSWORD=替换为强密码
DB_HOST=127.0.0.1
DB_NAME=ds_system
DATASHARE_DB_NAME=ds_data

JWT_SECRET_KEY=替换为openssl-rand-hex-32
SECRET_KEY=替换为openssl-rand-hex-32

APP_HOST=127.0.0.1
APP_PORT=5001
UPLOAD_FOLDER=/var/lib/ds-system/uploads
MYSQLDUMP_PATH=/usr/bin/mysqldump

ADMIN_INIT_USERNAME=admin
ADMIN_INIT_PASSWORD=替换为首次管理员密码
```

生成密钥：

```bash
openssl rand -hex 32
```

权限：

```bash
sudo chown root:dssystem /opt/ds-system/.env
sudo chmod 640 /opt/ds-system/.env
```

## 7. 初始化数据库

```bash
sudo -u dssystem bash -c '
  set -a
  . /opt/ds-system/.env
  set +a
  cd /opt/ds-system
  .venv/bin/python -m backend.scripts.init_db
'
```

首次登录会强制改密。`init_db --reset` 会删除两个业务库，生产禁止使用。

## 8. 安装 systemd 服务

```bash
sudo cp /opt/ds-system/deploy/linux/ds-system.service /etc/systemd/system/ds-system.service
sudo systemctl daemon-reload
sudo systemctl enable --now ds-system
sudo systemctl status ds-system
```

查看日志：

```bash
sudo journalctl -u ds-system -f
sudo tail -f /opt/ds-system/logs/app.log
```

健康检查：

```bash
curl -s http://127.0.0.1:5001/api/auth/health | python3 -m json.tool
```

`status` 应为 `healthy`。

## 9. 配置 Nginx

```bash
sudo cp /opt/ds-system/deploy/linux/nginx-ds-system.conf /etc/nginx/sites-available/ds-system
sudo ln -sfn /etc/nginx/sites-available/ds-system /etc/nginx/sites-enabled/ds-system
sudo nano /etc/nginx/sites-available/ds-system   # 修改 server_name
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx
```

防火墙：

```bash
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
sudo ufw status
```

不要把 5001/3306 暴露到公网。

### 9.1 HTTPS（可选）

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d ds.example.lan
sudo certbot renew --dry-run
```

## 10. 备份与定时任务

内置 APScheduler 已负责：

| 时间 | 任务 |
| --- | --- |
| 02:00 | 备份数据库 + 上传目录 |
| 03:00 | 清理 30 天前回收站 |
| 04:00 | 清理 30 天前备份 |
| 05:00 | 审计日志归档 |

**默认不要再加 cron 备份，否则会重复执行。**

手动备份：

```bash
sudo -u dssystem bash -c '
  set -a; . /opt/ds-system/.env; set +a
  cd /opt/ds-system
  .venv/bin/python -m backend.scripts.backup_cli
'
```

备份文件：`/opt/ds-system/backups/ds_backup_YYYYMMDD_HHMMSS.zip`。

### 10.1 如果必须用 cron

只有在关闭应用内调度器（需自定义启动入口，向 `create_app` 传
`DISABLE_SCHEDULER=True`；当前没有独立环境变量开关）时，才使用 cron：

```cron
0 2 * * * dssystem cd /opt/ds-system && /usr/bin/env bash -c 'set -a; . ./.env; set +a; .venv/bin/python -m backend.scripts.backup_cli' >> /opt/ds-system/logs/backup.log 2>&1
```

## 11. 恢复与演练

### 11.1 恢复演练（先做）

```bash
BACKUP=/opt/ds-system/backups/ds_backup_20261208_020000.zip
TMP=$(mktemp -d)
unzip -q "$BACKUP" -d "$TMP"

sudo mysql -e "DROP DATABASE IF EXISTS ds_system_drill; CREATE DATABASE ds_system_drill DEFAULT CHARACTER SET utf8mb4;"
sudo mysql -e "DROP DATABASE IF EXISTS ds_data_drill; CREATE DATABASE ds_data_drill DEFAULT CHARACTER SET utf8mb4;"
sudo mysql ds_system_drill < "$TMP/ds_system.sql"
sudo mysql ds_data_drill   < "$TMP/ds_data.sql"

sudo mysql -e "SELECT COUNT(*) FROM ds_system_drill.users;"
sudo mysql -e "SELECT COUNT(*) FROM ds_system_drill.nodes;"
sudo mysql -e "SELECT COUNT(*) FROM ds_system_drill.table_meta;"

# 核对无误后删除演练库
sudo mysql -e "DROP DATABASE ds_system_drill; DROP DATABASE ds_data_drill;"
rm -rf "$TMP"
```

### 11.2 生产恢复

> 会覆盖业务库与上传目录，必须在维护窗口执行。

```bash
sudo systemctl stop ds-system

BACKUP=/opt/ds-system/backups/ds_backup_20261208_020000.zip
TMP=$(mktemp -d)
unzip -q "$BACKUP" -d "$TMP"

sudo mysql -e "DROP DATABASE IF EXISTS ds_system; CREATE DATABASE ds_system DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
sudo mysql -e "DROP DATABASE IF EXISTS ds_data;   CREATE DATABASE ds_data   DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
sudo mysql ds_system < "$TMP/ds_system.sql"
sudo mysql ds_data   < "$TMP/ds_data.sql"

sudo rsync -a --delete "$TMP/uploads/" /var/lib/ds-system/uploads/
sudo chown -R dssystem:dssystem /var/lib/ds-system/uploads

rm -rf "$TMP"
sudo systemctl start ds-system
curl -s http://127.0.0.1:5001/api/auth/health | python3 -m json.tool
```

## 12. 升级与回滚

```bash
sudo systemctl stop ds-system

# 1. 备份
sudo -u dssystem bash -c '
  set -a; . /opt/ds-system/.env; set +a
  cd /opt/ds-system && .venv/bin/python -m backend.scripts.backup_cli
'

# 2. 更新代码
sudo -u dssystem git -C /opt/ds-system pull

# 3. 更新依赖与前端
cd /opt/ds-system
sudo -u dssystem HOME=/opt/ds-system uv pip install -r requirements.txt
cd frontend
sudo npm ci
sudo npm run build
sudo chown -R dssystem:dssystem dist node_modules

# 4. 如有迁移脚本，在此执行
# 5. 启动
sudo systemctl start ds-system
```

回滚：

```bash
sudo systemctl stop ds-system
sudo -u dssystem git -C /opt/ds-system checkout <上一个可用提交>
cd /opt/ds-system/frontend && sudo npm ci && sudo npm run build
sudo systemctl start ds-system
```

如数据库结构已变化，按计划文档回退，或从备份恢复。

## 13. RHEL / Rocky Linux 差异

```bash
sudo dnf install -y git unzip nginx mysql-server
sudo systemctl enable --now mysqld nginx
```

防火墙：

```bash
sudo firewall-cmd --permanent --add-service=http
sudo firewall-cmd --permanent --add-service=https
sudo firewall-cmd --reload
```

SELinux 允许 Nginx 反代本机端口：

```bash
sudo setsebool -P httpd_can_network_connect 1
```

如上传目录使用非标准路径，按需设置：

```bash
sudo semanage fcontext -a -t httpd_sys_rw_content_t "/var/lib/ds-system/uploads(/.*)?"
sudo restorecon -Rv /var/lib/ds-system/uploads
```

## 14. 常见问题

| 现象 | 处理 |
| --- | --- |
| `status=degraded` | 看 health 的 `checks`：db/tables/mysqldump/目录权限 |
| 备份失败 | `MYSQLDUMP_PATH=/usr/bin/mysqldump`；`ds_app` 有导出权限 |
| 上传 413 | 同时改 `.env MAX_CONTENT_LENGTH` 与 Nginx `client_max_body_size` |
| 502 Bad Gateway | `systemctl status ds-system`；确认 5001 监听 |
| 目录不可写 | `chown -R dssystem:dssystem`，检查 systemd `ReadWritePaths` |
| MySQL 8 认证失败 | `uv pip install cryptography`；确认账号 host 为 `127.0.0.1` |
| SELinux 拒绝反代 | `setsebool -P httpd_can_network_connect 1` |
| 时间不对 | `timedatectl set-timezone Asia/Shanghai` |
