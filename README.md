# DS-System

> 局域网资料归档与知识库系统。暖纸、墨字、朱砂的档案馆视觉，面向 50 人以内的小团队。

- 组织方式：分类树统一挂载「资料表」与「文档」
- 权限模型：节点级 `只读 / 可编辑 / 可管理`，支持用户组、访问申请与通知
- 数据能力：表格字段设计、行 CRUD、导入导出、附件、文档版本与回滚
- 运维能力：审计日志、回收站、每日备份、健康检查、Windows 服务 / Linux systemd
- 部署形态：内网单机，MySQL 双库（系统库 + 物理数据表库），waitress 托管

## 目录

- [功能概览](#功能概览)
- [技术栈](#技术栈)
- [系统架构](#系统架构)
- [快速开始（Windows 开发）](#快速开始windows-开发)
- [配置说明](#配置说明)
- [测试与验收](#测试与验收)
- [生产部署](#生产部署)
- [数据与安全边界](#数据与安全边界)
- [项目结构](#项目结构)
- [文档索引](#文档索引)
- [常见问题](#常见问题)

## 功能概览

### 账号与权限

- 自助注册（待审核）、管理员审核、停用/启用、重置密码、强制改密
- 管理员 / 普通用户两种角色；JWT 单点登录标识，重复登录会使旧令牌失效
- 个人设置页：展示用户名、角色、状态与注册时间；自助修改邮箱（格式与唯一性校验），
  改密并入同页，可取消或登出，改密成功后重新登录
- 节点级 ACL：`view（只读）`、`edit（可编辑）`、`manage（可管理）`
- ACL 支持继承、用户与用户组授权、授权面板查看直接/继承权限
- 受保护节点整棵子树隐藏；受限叶子只返回名称、类型与「申请访问」入口
- 访问申请提交、批准、驳回；站内通知与未读计数

### 资料组织

- 分类树最多 5 层，同一分类下最多 200 个直接子节点
- 侧栏支持名称/类型快速筛选、全键盘导航、类型徽章与权限降噪
- 文档支持 `md/txt/docx/pdf/jpg/jpeg/png/xlsx/csv/pptx/ppt/zip/rar/7z/tar/gz`
- Markdown / TXT 在线编辑；DOCX / PDF / 图片在线预览；其余类型下载查看
- docx 高保真预览：保留字体、字号、颜色、对齐、缩进、表格、图片、分页与页眉页脚
- Markdown 所见即所得编辑：Vditor 本地资源离线可用，中文输入法与表格体验友好
- Markdown 支持插入图片：图片独立存储并按文档权限签名鉴权，保存后重新打开仍可显示
- 文档版本最多保留 10 个；支持上传新版本、回滚、下载指定版本
- PDF 预览最多渲染前 20 页，单文件预览上限 20MB
- 全局搜索按权限过滤；资料表行命中按表聚合，单表最多预览前 5 行并明确提示

### 资料表

- 字段类型：单行文本、多行文本、整数、小数（18,4）、日期、日期时间、布尔、下拉、附件
- 支持字段设计建表、Excel/CSV 导入建表、批量导入行、行编辑/删除、排序、筛选
- 服务端分页，每页可选 `20 / 50 / 100 / 500`，万行级数据不一次性渲染
- 单次导入上限 5000 行；单次导出行数由 `MAX_EXPORT_ROWS` 控制（默认 20 万）
- 表头复选框支持全选当前页、跨页保留与清空选择；批量删除单事务删除选中行并清理附件，
  确认框会提示行数与可统计的附件数
- 选中导出现在支持 xlsx 与“含附件 ZIP”，只导出选中行；选中态不携带 `f_` 筛选，
  请求参数 `ids` 上限 5000 行
- 行附件入口：新增行保存后可直接上传，编辑行抽屉内可上传/下载/删除；
  不建附件字段也可用“默认附件”槽位，表格自动补虚拟“附件”列
- 附件面板显示单行合计大小与图片缩略图；只读用户仅可下载；复选框列与操作列 sticky

### 安全与运维

- 审计日志覆盖登录、权限、数据、回收站与备份操作
- 回收站 30 天保留，可整批恢复或彻底删除
- 每日 02:00 备份数据库与上传目录，保留 30 天
- 健康检查覆盖数据库、表结构、上传/备份目录、mysqldump、磁盘、备份年龄、审计表体量
- 日志按天轮转，保留 30 天；审计日志默认保留 180 天并归档为 CSV.GZ

## 技术栈

| 层 | 选型 |
| --- | --- |
| 后端 | Python 3.11、Flask 3、Flask-SQLAlchemy、Flask-JWT-Extended |
| 数据库 | MySQL 8（`ds_system` 系统库 + `ds_data` 物理数据表库） |
| 定时任务 | APScheduler（Asia/Shanghai） |
| 生产服务 | waitress |
| 前端 | Vue 3、Pinia、Vue Router、Axios、Vite |
| 样式 | Tailwind CSS + 自定义 Archive 设计令牌 |
| 字体 | Noto Serif SC / Source Serif 4 / Noto Sans SC / Manrope / JetBrains Mono（本地打包，无外网依赖） |
| 测试 | pytest、Vitest、Playwright |

## 系统架构

```text
浏览器
  │  HTTP / HTTPS
  ▼
Nginx（可选，推荐生产使用）
  │  reverse proxy
  ▼
waitress（Flask 应用，默认 :5001）
  ├── 静态资源：frontend/dist
  ├── REST API：/api/*
  ├── 文件：backend/uploads/
  └── APScheduler：备份 / 回收站 / 审计归档
        │
        ▼
MySQL 8
  ├── ds_system：用户、节点树、ACL、审计、通知、文档元数据
  └── ds_data：每张资料表对应的物理表
```

## 快速开始（Windows 开发）

### 环境要求

- Windows 10/11 或 Windows Server 2019+
- PowerShell 7（`pwsh`）
- Python 3.11
- Node.js 20 LTS+（推荐 22 LTS）
- MySQL 8.0，默认 `127.0.0.1:3306`
- `uv`（Python 包管理）

### 1. 建库

```sql
CREATE DATABASE ds_system DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE ds_data   DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 2. 配置

```powershell
Copy-Item .env.example .env
notepad .env
```

至少修改：

- `DB_USER` / `DB_PASSWORD` / `DB_HOST`
- `JWT_SECRET_KEY` / `SECRET_KEY`（强随机）
- `ADMIN_INIT_USERNAME` / `ADMIN_INIT_PASSWORD`
- `MYSQLDUMP_PATH`（Windows 下指向真实的 `mysqldump.exe`）

### 3. 安装依赖

```powershell
uv venv --python 3.11
.\.venv\Scripts\Activate.ps1
uv pip install -r requirements.txt

cd frontend
npm install
cd ..
```

### 4. 初始化数据库

```powershell
.\.venv\Scripts\python.exe -m backend.scripts.init_db
```

管理员由 `ADMIN_INIT_USERNAME` / `ADMIN_INIT_PASSWORD` 创建，首次登录强制改密。
`init_db --reset` 会删除并重建两个业务库，日常禁止使用。

### 5. 启动

```powershell
# 终端 1：后端
.\.venv\Scripts\python.exe app.py

# 终端 2：前端
cd frontend
npm run dev
```

访问 `http://127.0.0.1:5173`。Vite 会把 `/api` 代理到 `http://127.0.0.1:5001`。

如需演示数据：

```powershell
$env:ADMIN_PASSWORD='当前管理员密码'
.\.venv\Scripts\python.exe -m backend.scripts.seed_demo
```

### 6. 启动演示站（局域网可访问）

演示站复用 `ds_system_demo_test` / `ds_data_demo_test` 与
`backend/uploads_demo_test`，**不重建、不清空任何数据**，适合给客户或同事长期访问。

```powershell
$env:DEMO_HOST='0.0.0.0'   # 默认值，监听全部网卡
$env:DEMO_PORT='5010'      # 默认值
.\.venv\Scripts\python.exe backend\scripts\demo_server.py
```

启动后本机访问 `http://127.0.0.1:5010`，局域网内其他机器访问
`http://<本机局域网IP>:5010`（用 `ipconfig` 查看 IPv4 地址）。

注意事项：

- 演示启动器只接受以 `_test` / `_e2e` / `_probe` / `_bench` 结尾的库名，指向
  `ds_system` / `ds_data` 会直接拒绝，不会建立连接。
- 不要用 `run_e2e_server.py` 当日常演示服务：它每次启动都会 `DROP` 并重建 E2E 库。
- 其他机器访问不了时，先确认两台机器在同一网段，再以管理员身份放行端口：

```powershell
New-NetFirewallRule -DisplayName "DS-System Demo 5010" -Direction Inbound `
  -Protocol TCP -LocalPort 5010 -Action Allow -Profile Private,Domain
```

## 配置说明

配置优先级：环境变量 > 项目根 `.env` > `backend/config.py` 默认值。

| 变量 | 说明 | 默认 |
| --- | --- | --- |
| `DB_USER` / `DB_PASSWORD` | MySQL 账号 | `root` / `root` |
| `DB_HOST` / `DB_PORT` | MySQL 地址与端口 | `localhost` / `3306` |
| `DB_NAME` | 系统库 | `ds_system` |
| `DATASHARE_DB_NAME` | 物理数据表库 | `ds_data` |
| `DATASHARE_DB_BIND` | SQLAlchemy 绑定名 | `data` |
| `JWT_SECRET_KEY` | JWT 签名密钥 | 开发默认值（生产必须改） |
| `JWT_ACCESS_TOKEN_EXPIRES` | 令牌有效期（秒） | `3600` |
| `SECRET_KEY` | Flask 会话密钥 | 开发默认值（生产必须改） |
| `UPLOAD_FOLDER` | 上传根目录 | `backend/uploads` |
| `MAX_CONTENT_LENGTH` | 单文件上限（MB） | `100` |
| `APP_HOST` / `APP_PORT` | waitress 监听 | `0.0.0.0` / `5001` |
| `WAITRESS_THREADS` | waitress 线程数 | `8` |
| `MYSQLDUMP_PATH` | `mysqldump` 路径 | 代码中的 Windows 示例路径 |
| `ADMIN_INIT_USERNAME` / `ADMIN_INIT_PASSWORD` | 初始化管理员 | `admin` / 示例值 |
| `AUDIT_RETENTION_DAYS` | 审计保留天数，0 为永不清理 | `180` |
| `HEALTH_MIN_DISK_GB` | 备份盘最低可用空间 | `2` |
| `HEALTH_MAX_BACKUP_AGE_HOURS` | 备份最大年龄 | `48` |
| `HEALTH_MAX_AUDIT_ROWS` | 审计表行数告警阈值 | `1000000` |
| `SEARCH_BUDGET_MS` | 单次搜索耗时预算 | `1500` |
| `SEARCH_MAX_TABLES_SCANNED` | 搜索扫描表上限 | `200` |
| `MAX_EXPORT_ROWS` | 单次导出行数上限，0 为不限 | `200000` |
| `EXPORT_HINT_ROWS` | 大数据量导出提示阈值 | `50000` |

> 生产环境必须替换 `.env.example` 中的所有示例密钥与密码，且 `.env` 不得提交到仓库。

## 测试与验收

```powershell
# 后端（串行；测试库固定 ds_system_test / ds_data_test）
.\.venv\Scripts\python.exe -m pytest -q

# 前端
cd frontend
npm run test:unit
npm run test:contrast

# E2E（需要独立 E2E 库；禁止并行）
$env:DS_ADMIN_PASSWORD='管理员密码'
$env:E2E_SYSTEM_DB='ds_system_e2e'
$env:E2E_DATA_DB='ds_data_e2e'
npm run test:e2e
```

当前基线（2026-12-09）：

- pytest **533 passed**
- Vitest **165 passed / 27 files**
- E2E **65 passed / 0 skipped**
- `npm run build` 通过
- `npm run test:contrast` 通过

测试铁律见 `AGENTS.md` 第十节：破坏性测试必须先装间谍；业务库 `ds_system` / `ds_data` 只允许只读核对。

## 生产部署

完整手册：

- 部署总览：`deploy/README.md`
- Docker 一键部署（推荐）：`deploy/docker/README.md`
- Windows：`deploy/windows.md`
- Linux：`deploy/linux.md`

最小 Docker 流程（Linux 服务器）：

```bash
cd frontend && npm ci && npm run build && cd ..
cd deploy/docker
cp .env.example .env      # 修改密码与密钥
docker compose up -d --build
curl -fsS http://127.0.0.1:5010/api/auth/health
```

内网断网环境：先在联网机器构建镜像并 `docker save`，到服务器 `docker load` 后
用 `docker compose -f docker-compose.yml -f docker-compose.offline.yml up -d --no-build`
启动。完整步骤见 `deploy/docker/README.md` 的「断网部署」章节。

最小生产流程（Windows）：

```powershell
uv venv --python 3.11
.\.venv\Scripts\Activate.ps1
uv pip install -r requirements.txt
cd frontend; npm ci; npm run build; cd ..
.\.venv\Scripts\python.exe -m backend.scripts.init_db
pwsh -ExecutionPolicy Bypass -File deploy\install_service.ps1 -ProjectRoot <项目绝对路径>
```

最小生产流程（Linux systemd + Nginx）见 `deploy/linux.md`，包含 unit、Nginx、防火墙、备份、恢复与演练命令。

## 数据与安全边界

- 仅供内网使用，不建议直接暴露公网；如需公网访问，必须加 HTTPS、WAF/限流与强口令策略
- 数据库只监听内网/本机；不要把 3306 暴露到公网
- `.env`、`backups/`、`backend/uploads/`、`logs/`、`.venv/`、`node_modules/` 一律不提交
- 每日备份必须落到另一块磁盘或另一台机器；本机备份无法防磁盘损坏
- 恢复前必须先做恢复演练，确认备份可导入临时库并核对行数
- 系统不提供 OCR：扫描图片可以归档、预览与下载，但不会把图片文字转为可搜索正文

## 项目结构

```text
DS-System/
├── backend/
│   ├── models/          # 用户、节点、ACL、资料表、文档、通知、审计
│   ├── routes/          # /api/auth、/api/nodes、/api/tables、/api/documents ...
│   ├── services/        # ACL、资料表、文档、搜索、备份、健康检查、调度
│   ├── scripts/         # init_db、run_waitress、backup_cli、check_env ...
│   ├── uploads/         # 上传文件（不提交）
│   └── app.py           # 应用工厂
├── frontend/
│   ├── src/             # Vue 3 + Pinia + Router
│   ├── dist/            # 构建产物（不提交）
│   └── src/styles/      # Archive 设计令牌
├── deploy/              # Windows / Linux 部署、备份、恢复、演练
├── docs/                # 规格、计划、Review、客户讲解
├── tests/               # pytest
└── requirements.txt
```

## 文档索引

- `docs/README.md`：文档总索引
- `docs/guides/DS-System-客户讲解.md`：面向客户的讲解手册与演示脚本
- `deploy/README.md`：部署总览
- `deploy/windows.md`：Windows 详细部署
- `deploy/linux.md`：Linux 详细部署
- `docs/superpowers/specs/`：规格
- `docs/superpowers/plans/`：分阶段实施计划
- `docs/superpowers/reviews/`：复盘与验收记录

## 常见问题

| 现象 | 排查 |
| --- | --- |
| 健康检查 503 | 看 `checks`：数据库、表结构、uploads/backups 可写、mysqldump 路径、旧表残留 |
| 备份失败 | `MYSQLDUMP_PATH` 是否指向真实可执行文件；数据库账号是否有导出权限 |
| 登录后立刻失效 | 同账号在其他位置登录会顶掉旧令牌；确认没有被单点登录替换 |
| 上传 413 | `MAX_CONTENT_LENGTH` 与 Nginx `client_max_body_size` 都要放大 |
| 前端 API 404 | 生产环境确认 Nginx 把 `/api` 反代到 waitress；开发环境确认 Vite 代理 |
| MySQL 8 连接报 `cryptography` | 执行 `uv pip install cryptography`，或改用支持 TLS 的连接方式 |
| 长文/PDF 滚动时侧栏消失 | 已修复；若旧版本仍出现，确认已升级到最新提交并重新构建前端 |

## 开发约定

- 本项目为私有单人项目，不引入 PR 流程、CI、CHANGELOG
- 每个 Task 一次提交；提交信息格式见 `AGENTS.md`
- 所有命令在项目根执行；Python 统一 `.venv\Scripts\python.exe`
- 前端命令在 `frontend/` 执行
- 测试串行执行，禁止 pytest xdist / Playwright 并行
