# DS-System 演示站 Docker 部署

适用于内网 Linux 服务器，给同事短期试用。应用与 MySQL 各一个容器，
MySQL 不映射宿主机 3306，避免与服务器上已有数据库冲突。

## 1. 目录约定

```text
/home/youhebuke/ds-system-demo/
├── docker-compose.yml
├── .env
├── init/
│   ├── 00_app_user.sh
│   └── 10_demo.sql          # 演示库导出文件，不提交仓库
├── uploads/                 # 上传文件，宿主机可直接备份
├── backups/                 # 应用备份落盘
└── logs/                    # 应用日志
```

## 2. 首次部署

```bash
cd /home/youhebuke/ds-system-demo
cp .env.example .env
chmod 600 .env
# 编辑 .env，替换所有 CHANGE_ME

docker compose up -d --build
docker compose ps
docker compose logs -f app
```

首次启动时 `init/10_demo.sql` 会自动导入演示库；只在 MySQL 数据卷为空时执行一次。

## 3. 访问

```text
http://<服务器局域网IP>:5010
```

健康检查：

```bash
curl -fsS http://127.0.0.1:5010/api/auth/health
```

## 4. 演示数据

- 演示库：`ds_system_demo_test` / `ds_data_demo_test`
- 上传文件：宿主机 `./uploads`
- 备份：宿主机 `./backups`
- 日志：宿主机 `./logs`

重新导入演示数据（会清空当前演示库）：

```bash
docker compose down
docker volume rm ds-system-demo_mysql_data
rm -rf ./uploads/*
docker compose up -d --build
```

> 删除卷是不可逆操作；执行前确认卷名，且只允许删除 `ds-system-demo_*` 演示卷。
> `./uploads` 也只允许在演示环境中清空。

## 5. 常用运维

```bash
# 查看状态
docker compose ps

# 查看日志
docker compose logs -f --tail=200 app

# 重启应用
docker compose restart app

# 更新代码后重建应用镜像
docker compose up -d --build app

# 停止但保留数据
docker compose down

# 停止并删除数据卷（彻底清空演示环境）
docker compose down -v
```

## 6. 备份与恢复

应用内置每日 02:00 备份任务，备份写入 `./backups`。也可以手动触发：

```bash
docker compose exec app python -c \
  "from backend.app import create_app; from backend.services.backup import create_backup; \
   app=create_app({'DISABLE_SCHEDULER': True}); \
   ctx=app.app_context(); ctx.push(); print(create_backup())"
```

恢复前先在临时库验证备份可导入，再停止应用、替换数据卷内容。生产环境请勿直接覆盖。

## 7. 安全边界

- 仅内网使用，不要把 5010 直接暴露到公网。
- `.env` 权限保持 600，禁止提交仓库。
- MySQL 只在 Docker 内部网络监听，不映射宿主机端口。
- 演示账号密码与正式环境隔离，试用结束后可直接 `docker compose down -v` 销毁。
