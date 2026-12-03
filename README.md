# DS-System - 局域网知识库与资料共享系统

## 项目介绍

DS-System 是一个基于 Flask 和 Vue.js 的私有局域网知识库系统，面向 50 人以内的小团队。系统以节点树组织分类、资料表与文档，内置权限控制、访问申请、审计日志、回收站与每日备份，适合长期内网使用。

## 功能特性

### 账号与权限
- 账号注册、审核、登录、登出与强制改密
- 管理员/普通用户角色，JWT 单点登录校验
- 节点级 ACL：查看、编辑、管理、导出
- 受保护节点整棵子树隐藏，受限叶子只返回名称与类型
- 用户组、访问申请、通知与授权面板

### 知识库
- 分类树统一组织资料表与文档
- 资料表字段设计、行 CRUD、导入导出与附件
- 文档上传、版本、回滚、预览与正文抽取
- 全文搜索，按权限过滤结果
- 回收站保留 30 天，可恢复或彻底删除

### 运维
- 审计日志覆盖登录、权限、数据与备份操作
- 每日数据库与上传目录备份，保留 30 天
- 应用日志按天轮转，保留 30 天
- waitress 托管，nssm 注册 Windows 服务

## 技术栈

### 后端
- Python 3.11
- Flask 3 + Flask-SQLAlchemy
- Flask-JWT-Extended 认证
- MySQL 8.0.45（`ds_system` 系统库 + `ds_data` 物理表库）
- APScheduler 定时任务、waitress 生产托管

### 前端
- Vue.js 3
- Pinia 状态管理（**注意：不是Vuex**）
- Vue Router 路由管理
- Axios HTTP客户端
- Tailwind CSS 样式框架
- Vite 构建工具

## 安装和配置

### 环境要求
- Windows 10/11 或 Windows Server 2019+
- Python 3.11
- Node.js 18+
- MySQL 8.0.45

### 1. 克隆项目

```bash
git clone https://github.com/uf9n1x/DS-System.git
cd DS-System
```

### 2. 后端配置

#### 2.1 安装 Python 依赖

本项目固定使用 `uv` 管理依赖，虚拟环境位于 `.venv`：

```powershell
uv venv --python 3.11
.\.venv\Scripts\Activate.ps1
uv pip install -r requirements.txt
```

#### 2.2 数据库配置

1. 创建两个MySQL数据库：
   - 系统库：`ds_system`（用户、节点树、ACL、审计、通知等）
   - 物理数据表库：`ds_data`（各资料表的物理数据表）

2. 在MySQL中执行以下命令：

```sql
CREATE DATABASE ds_system DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE ds_data DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

3. 配置说明

项目的配置主要通过`backend/config.py`文件管理，支持三种配置方式（优先级从高到低）：

**方式1：环境变量**（推荐用于生产环境）
```bash
# 示例：设置环境变量
set DB_USER=root
set DB_PASSWORD=your_password
set DEBUG=False
```

**方式2：.env文件**（推荐用于开发环境）
创建`.env`文件在项目根目录下，添加以下配置：

```env
# 数据库配置
DB_USER=root
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=3306
DB_NAME=ds_system
DATASHARE_DB_NAME=ds_data
DATASHARE_DB_BIND=data

# JWT配置
JWT_SECRET_KEY=a-very-secure-jwt-secret-key-change-this-in-production
JWT_ACCESS_TOKEN_EXPIRES=3600

# Flask配置
DEBUG=True
SECRET_KEY=your-flask-secret-key-change-this-in-production

# 文件上传配置
UPLOAD_FOLDER=backend/uploads
MAX_CONTENT_LENGTH=100
```

**方式3：默认值**（在`backend/config.py`中定义）
如果没有设置环境变量或.env文件，系统将使用`backend/config.py`中定义的默认值。

**注意**：
- 请将`your_password`、`your-flask-secret-key-change-this-in-production`等替换为实际的值
- 数据库排序规则可以根据实际需求调整，系统支持`utf8mb4_general_ci`和`utf8mb4_unicode_ci`
- `.env`文件是可选的，如果不创建，系统将使用默认值
- 生产环境建议使用环境变量配置，更安全

#### 2.3 初始化数据库

```powershell
.\.venv\Scripts\Activate.ps1
.venv\Scripts\python.exe -m backend.scripts.init_db
```

管理员账号由 `ADMIN_INIT_USERNAME` / `ADMIN_INIT_PASSWORD` 决定，首次登录强制改密。`--reset` 会删除并重建两个业务库，日常请勿使用。

### 3. 前端配置

#### 3.1 安装Node.js依赖

```bash
cd frontend
npm install
```

#### 3.2 API地址配置

**重要说明**：前端API地址采用相对路径配置，无需手动修改！

- 前端代码中已在`src/main.js`中配置`axios.defaults.baseURL = '/api'`
- 开发环境下，Vite开发服务器会自动将`/api`请求代理到后端服务
- 生产环境下，需要通过Web服务器（如Nginx）配置反向代理

**Vite开发服务器代理配置**：
前端已内置Vite代理配置，无需手动修改。代理配置位于`vite.config.js`中，会自动将`/api`请求代理到`http://localhost:5001`

## 运行项目

### 本地开发调试启动方式

**步骤1：启动后端服务**

```powershell
# 在项目根目录下
# 确保已激活虚拟环境
.\.venv\Scripts\python.exe app.py
```

后端服务将运行在 `http://0.0.0.0:5001`

**步骤2：启动前端开发服务器**

```powershell
# 在frontend目录下
npm run dev
```

前端开发服务器将运行在 `http://localhost:5173`

**步骤3：访问系统**

在浏览器中访问：`http://localhost:5173`

**注意事项**：
- 确保MySQL服务已启动
- 确保后端服务和前端开发服务器都在运行
- 前端会自动将所有`/api`请求代理到后端服务

### 生产环境部署

生产环境使用 waitress 托管，并由 nssm 注册为 Windows 服务，完整步骤见 `deploy/README.md`。核心命令：

```powershell
pwsh -ExecutionPolicy Bypass -File deploy\install_service.ps1
pwsh -ExecutionPolicy Bypass -File deploy\backup_task.ps1
```

部署注意事项：

- 服务使用专用低权限账号运行，不使用 Administrator
- `.env` 必须设置强密码与强密钥，且不提交到仓库
- 防火墙只开放必要端口，数据库仅监听本机
- 备份目录 `backups/` 与日志目录 `logs/` 不进入版本库

## 数据库初始化（第一阶段）

1. 确认本机 MySQL 8.0 已启动。
2. 复制 `.env.example` 为 `.env`，按实际账号修改。
3. 执行：

```powershell
.\.venv\Scripts\Activate.ps1
.venv\Scripts\python.exe -m backend.scripts.init_db
```

4. 运行测试：

```powershell
.venv\Scripts\python.exe -m pytest -v
```

说明：

- 默认管理员账号由 `ADMIN_INIT_USERNAME` / `ADMIN_INIT_PASSWORD` 决定，首次登录强制改密。
- `--reset` 会删除并重建 `ds_system` 与 `ds_data`，需二次确认；日常请勿使用。
- 测试使用独立库 `ds_system_test` / `ds_data_test`，不会写入业务库。

## 项目结构

```
DS-System/
├── backend/
│   ├── models/            # 用户、节点、ACL、资料表、文档、通知等模型
│   ├── routes/            # /api/auth、/api/nodes、/api/tables、/api/documents 等
│   ├── services/          # ACL、节点、资料表、文档、回收站、备份、调度
│   ├── scripts/           # init_db、migrate_phase2、backup_cli、run_waitress
│   ├── utils/             # 认证、数据库与通用工具
│   ├── uploads/           # 上传文件（不提交）
│   ├── app.py             # 应用工厂
│   ├── config.py          # 配置
│   ├── logging_config.py  # 日志轮转
│   └── errors.py          # 统一异常
├── frontend/
│   ├── src/               # Vue 3 + Pinia + Router 源码
│   ├── dist/              # 构建产物（不提交）
│   └── vite.config.js     # 开发代理
├── deploy/                # nssm 服务、备份任务、恢复脚本与手册
├── docs/superpowers/      # 规格与分阶段实施计划
├── tests/                 # pytest 用例
├── app.py                 # 开发入口
└── requirements.txt
```

## 核心配置说明

### 1. 后端配置文件（backend/config.py）

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| DB_USER | 数据库用户名 | root |
| DB_PASSWORD | 数据库密码 | root |
| DB_HOST | 数据库主机 | localhost |
| DB_PORT | 数据库端口 | 3306 |
| DB_NAME | 系统库名称 | ds_system |
| DATASHARE_DB_NAME | 物理数据表库名称 | ds_data |
| DATASHARE_DB_BIND | 物理数据表库绑定名 | data |
| JWT_SECRET_KEY | JWT密钥 | a-very-secure-jwt-secret-key-1234567890 |
| JWT_ACCESS_TOKEN_EXPIRES | JWT令牌过期时间（秒） | 3600 |
| UPLOAD_FOLDER | 文件上传目录 | backend/uploads |
| MAX_CONTENT_LENGTH | 最大文件大小（MB） | 100 |
| DEBUG | 调试模式 | False |
| SECRET_KEY | Flask密钥 | your-flask-secret-key |

### 2. 前端核心配置

#### 2.1 API配置（src/main.js）
```javascript
// 配置axios基础URL，使用相对路径
axios.defaults.baseURL = '/api'
```

#### 2.2 Vite代理配置（vite.config.js）
```javascript
// 已内置代理配置，无需手动修改
// 会自动将/api请求代理到http://localhost:5001
```

#### 2.3 状态管理
- 使用**Pinia**进行状态管理，不是Vuex
- 状态定义在`src/store/`目录下的各个模块文件中

## 开发注意事项

### 1. API请求格式

所有API请求都使用相对路径，例如：
- 用户登录：`POST /api/auth/login`
- 获取文件列表：`GET /api/files`
- 上传文件：`POST /api/files`

### 2. 状态管理

- 使用`useAuthStore()`、`useFilesStore()`等钩子函数访问状态
- 示例：
  ```javascript
  import { useAuthStore } from '../store/auth'
  const authStore = useAuthStore()
  authStore.login(credentials)
  ```

### 3. 数据库迁移

- 系统使用SQLAlchemy ORM，不使用Alembic等迁移工具
- 修改模型后，需要删除旧的数据库表并重新运行应用创建新表
- 生产环境中建议先备份数据再进行模型修改

## 常见问题

### 1. 无法连接到数据库
- 检查数据库服务是否正常运行
- 检查数据库配置是否正确
- 检查数据库用户权限
- 确保已创建所需的数据库

### 2. 文件上传失败
- 检查文件大小是否超过限制（默认100MB）
- 检查上传目录权限
- 检查网络连接

### 3. 前端无法连接到后端
- 确保后端服务正在运行
- 确保前端开发服务器正在运行
- 检查浏览器控制台是否有CORS错误
- 检查Vite代理配置是否正确

### 4. 登录失败
- 检查用户名和密码是否正确
- 检查JWT令牌是否过期
- 检查同一账号是否在其他地方登录

### 5. 数据库排序规则问题
- 系统支持`utf8mb4_general_ci`和`utf8mb4_unicode_ci`排序规则
- 可以根据实际需求在创建数据库时指定
- 不同排序规则可能会影响字符串比较和排序结果

## 开发约定

- 本项目为私有单人项目，不引入 PR 流程、CI 与外部贡献指南
- 每个任务一次提交，提交信息格式见仓库根 `AGENTS.md`
- 测试串行执行，测试库固定 `ds_system_test` / `ds_data_test`
- 所有数据库表与字段必须有中文 COMMENT，新增 Python 函数必须有中文 docstring

## 生产部署

见 `deploy/README.md`。
