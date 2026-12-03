# DS-System 知识库 第一阶段实施计划：数据模型与权限内核

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把现有 Flask + Vue 项目改造成可测试的双库骨架，落地统一节点树、节点 ACL、审计与回收站内核，为后续资料表、文档、授权界面提供稳定地基。

**Architecture:** 采用应用工厂 `create_app()` 隔离测试与生产；系统库 `ds_system` 存用户、节点、ACL、审计，数据库 `ds_data` 存资料表物理数据。节点用物化路径 `path` 表示层级，有效权限在读取时沿父链计算，移动节点只改 `path`/`depth`，不复制 ACL。

**Tech Stack:** Python 3.11.14、Flask 3.0.0、Flask-JWT-Extended 4.6.0、Flask-SQLAlchemy 3.1.1、SQLAlchemy 2.1.9、PyMySQL 1.1.0、MySQL 8.0.45、pytest 8.3.4。

**Spec:** `docs/superpowers/specs/2026-12-02-ds-system-knowledge-base-design.md`

## Global Constraints

- 所有命令在 Windows PowerShell 中执行，工作目录为 `D:\Mytools\Code_editor\All_code_project\other\DS-System`。
- Python 命令统一使用 `.venv\Scripts\python.exe`；安装包前先执行 `.\.venv\Scripts\Activate.ps1`，再用 `uv pip install`，不使用 `pip`。
- 数据库固定为 `ds_system`（系统库）与 `ds_data`（物理数据表库）；测试库固定为 `ds_system_test` / `ds_data_test`。
- 权限强弱顺序固定为 `view` < `edit` < `manage`；只有 `manage` 可以授权；管理员 `admin` 对所有节点隐式拥有 `manage`。
- 节点最大层级 5 层；同一父节点最多 200 个子节点；同级分类名唯一；资料表显示名全库唯一；文档名允许重名。
- 保密节点对无 `view` 权限用户按“不存在”处理：树、详情、搜索、申请入口都不出现。
- 本计划只实现第一阶段；资料表物理 DDL、文档版本、通知、备份分别留给后续计划。
- 每个任务结束时必须运行对应测试；测试通过后**必须立即 `git commit`**（格式见仓库根 `AGENTS.md`），并回写本计划复选框。
- 所有新增 Python 函数必须写中文 docstring 或函数级注释。

---

## 文件结构（第一阶段）

```text
backend/
├── app.py                     # 应用工厂 create_app()
├── config.py                  # 双库配置、JWT、上传目录
├── errors.py                  # ApiError 与统一 JSON 错误处理
├── extensions.py              # cors / jwt / db（保持现有）
├── models/
│   ├── __init__.py            # 统一导出全部模型
│   ├── user.py                # 用户（状态机改造）
│   ├── user_group.py          # 用户组与成员
│   ├── node.py                # 统一节点树
│   ├── acl.py                 # 节点 ACL
│   └── audit.py               # 审计日志
├── services/
│   ├── __init__.py
│   ├── acl.py                 # 有效权限计算
│   ├── nodes.py               # 建/改/移/删/树裁剪
│   ├── audit.py               # 审计写入与查询
│   └── recycle_bin.py         # 软删除批次、恢复、彻底删除
├── routes/
│   ├── auth.py                # 注册/登录/改密（改造）
│   ├── admin_users.py         # 用户审核/停用/重置密码
│   ├── audit.py               # 审计查询
│   ├── nodes.py               # 节点树与 ACL 接口
│   └── recycle_bin.py         # 回收站接口
├── scripts/
│   ├── __init__.py
│   └── init_db.py             # 建库建表与初始管理员
└── utils/
    ├── auth.py                # 密码策略、当前用户
    └── db.py                  # MySQL 连接串拼装

tests/
├── conftest.py                # 测试库、事务夹具、用户工厂
├── helpers.py                 # 节点/ACL 构造辅助
├── test_app_factory.py
├── test_models.py
├── test_audit.py
├── test_auth.py
├── test_acl.py
├── test_nodes.py
├── test_nodes_api.py
└── test_recycle_bin.py
```

## 测试命令基线

```powershell
cd D:\Mytools\Code_editor\All_code_project\other\DS-System
.\.venv\Scripts\Activate.ps1
.venv\Scripts\python.exe -m pytest -v
```

---

### Task 1: 应用工厂与测试基座

**Files:**
- Create: `backend/app.py`
- Create: `backend/errors.py`
- Create: `backend/utils/db.py`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`
- Create: `tests/test_app_factory.py`
- Create: `pytest.ini`
- Modify: `app.py`
- Modify: `requirements.txt`

**Interfaces:**
- Produces: `backend.app.create_app(config_overrides: dict | None = None) -> Flask`
- Produces: `backend.errors.ApiError(message: str, status_code: int = 400, detail: dict | None = None)`
- Produces: pytest fixtures `app`、`db_session`、`client`、`make_user`、`login`

- [ ] **Step 1: 安装 pytest 并写入依赖**

```powershell
.\.venv\Scripts\Activate.ps1
uv pip install "pytest==8.3.4"
```

在 `requirements.txt` 末尾追加：

```text

# 测试
pytest==8.3.4
```

- [ ] **Step 2: 写失败的冒烟测试**

`tests/test_app_factory.py`：

```python
"""应用工厂与测试隔离的冒烟测试。"""


def test_health_endpoint(client):
    """健康检查接口应返回 200 与 healthy。"""
    response = client.get('/api/auth/health')

    assert response.status_code == 200
    assert response.get_json()['status'] == 'healthy'


def test_testing_config_uses_isolated_database(app):
    """测试应用必须连接独立的 ds_system_test 库。"""
    assert app.config['SQLALCHEMY_DATABASE_URI'].endswith('/ds_system_test')


def test_unknown_api_returns_json_404(client):
    """未知 API 路径应返回 JSON 404，而不是前端 HTML。"""
    response = client.get('/api/not-exist')

    assert response.status_code == 404
    assert response.get_json()['error'] == '接口不存在'
```

- [ ] **Step 3: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_app_factory.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.app'` 或 `fixture 'client' not found`。

- [ ] **Step 4: 实现应用工厂与连接串工具**

`backend/utils/db.py`：

```python
"""数据库连接串工具。"""

from urllib.parse import quote_plus


def build_mysql_uri(config):
    """
    根据配置字典生成 MySQL 连接串。

    Args:
        config: 包含 user/password/host/port/database 的字典。

    Returns:
        str: SQLAlchemy 可用的 mysql+pymysql 连接串。
    """
    user = quote_plus(str(config['user']))
    password = quote_plus(str(config['password']))
    return (
        f"mysql+pymysql://{user}:{password}@"
        f"{config['host']}:{config['port']}/{config['database']}?charset=utf8mb4"
    )
```

`backend/errors.py`：

```python
"""统一 API 错误定义与 JSON 错误处理。"""

from flask import jsonify, request
from werkzeug.exceptions import HTTPException

from .extensions import db


class ApiError(Exception):
    """业务异常，携带 HTTP 状态码与可选结构化详情。"""

    def __init__(self, message, status_code=400, detail=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.detail = detail


def register_error_handlers(app):
    """
    注册统一错误处理器。

    Args:
        app: Flask 应用实例。
    """

    @app.errorhandler(ApiError)
    def handle_api_error(error):
        """把业务异常转换为 JSON 响应，并回滚未提交事务。"""
        db.session.rollback()
        payload = {'error': error.message}
        if error.detail is not None:
            payload['detail'] = error.detail
        return jsonify(payload), error.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        """API 路径的 HTTP 异常统一返回 JSON。"""
        if request.path.startswith('/api/'):
            return jsonify({'error': error.description}), error.code
        return error
```

`backend/app.py`：

```python
"""应用工厂：创建并配置 Flask 应用实例。"""

import logging
import os
from datetime import timedelta

from flask import Flask, jsonify, send_file, send_from_directory

from .config import (
    DATASHARE_DB_BIND,
    DATASHARE_DB_CONFIG,
    DB_CONFIG,
    DEBUG,
    JWT_ACCESS_TOKEN_EXPIRES,
    JWT_SECRET_KEY,
    MAX_CONTENT_LENGTH,
    SECRET_KEY,
    UPLOAD_FOLDER,
)
from .errors import register_error_handlers
from .extensions import cors, db, jwt
from .utils.db import build_mysql_uri


def create_app(config_overrides=None):
    """
    创建 Flask 应用。

    Args:
        config_overrides: 测试或特殊部署场景下的配置覆盖字典。

    Returns:
        Flask: 已完成扩展、蓝图与静态路由注册的应用实例。
    """
    app = Flask(__name__, static_folder=None)
    app.config.update(
        SECRET_KEY=SECRET_KEY,
        JWT_SECRET_KEY=JWT_SECRET_KEY,
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(seconds=JWT_ACCESS_TOKEN_EXPIRES),
        UPLOAD_FOLDER=UPLOAD_FOLDER,
        MAX_CONTENT_LENGTH=MAX_CONTENT_LENGTH,
        SQLALCHEMY_DATABASE_URI=build_mysql_uri(DB_CONFIG),
        SQLALCHEMY_BINDS={DATASHARE_DB_BIND: build_mysql_uri(DATASHARE_DB_CONFIG)},
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={'pool_pre_ping': True, 'pool_recycle': 3600},
        DEBUG=DEBUG,
    )
    if config_overrides:
        app.config.update(config_overrides)

    app.json.ensure_ascii = False
    _configure_logging(app)
    _init_extensions(app)
    _register_jwt_hooks(app)
    _register_blueprints(app)
    _register_static_routes(app)
    register_error_handlers(app)
    return app


def _configure_logging(app):
    """配置生产日志；测试环境不写文件。"""
    if app.config.get('TESTING'):
        return
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[logging.FileHandler('app.log'), logging.StreamHandler()],
    )


def _init_extensions(app):
    """初始化 CORS、JWT 与数据库扩展。"""
    cors.init_app(
        app,
        origins="*",
        supports_credentials=True,
        expose_headers=["Authorization"],
    )
    jwt.init_app(app)
    db.init_app(app)


def _register_jwt_hooks(app):
    """注册 JWT 令牌校验与常见失败响应。"""
    from .models.user import User

    @jwt.token_verification_loader
    def verify_token_identifier(headers, payload):
        """校验令牌标识符与用户状态，保证同一账号只在一处登录。"""
        try:
            token_identifier = payload.get('token_identifier')
            user_id = payload.get('sub')
            if not token_identifier or not user_id:
                return False
            user = db.session.get(User, int(user_id))
            return bool(
                user
                and user.status == 'active'
                and user.jwt_token_identifier == token_identifier
            )
        except Exception:
            return False

    @jwt.unauthorized_loader
    def missing_token(reason):
        """缺少令牌时返回 401。"""
        return jsonify({'error': '未登录或令牌缺失'}), 401

    @jwt.invalid_token_loader
    def invalid_token(reason):
        """令牌无效时返回 401。"""
        return jsonify({'error': '令牌无效'}), 401

    @jwt.expired_token_loader
    def expired_token(jwt_header, jwt_payload):
        """令牌过期时返回 401。"""
        return jsonify({'error': '登录已过期，请重新登录'}), 401


def _register_blueprints(app):
    """注册现有路由蓝图。"""
    from .routes.auth import bp as auth_bp
    from .routes.data import bp as data_bp
    from .routes.files import bp as files_bp
    from .routes.users import bp as users_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(files_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(data_bp)


def _register_static_routes(app):
    """注册前端构建产物与 SPA 回退路由。"""
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    frontend_dist = os.path.join(project_root, 'frontend', 'dist')

    @app.route('/')
    def index():
        """返回前端首页。"""
        index_path = os.path.join(frontend_dist, 'index.html')
        if os.path.exists(index_path):
            return send_file(index_path)
        return jsonify({'error': 'Not found'}), 404

    @app.route('/assets/<path:path>')
    def frontend_assets(path):
        """返回 Vite 构建的 assets 静态文件。"""
        assets_dir = os.path.join(frontend_dist, 'assets')
        if os.path.exists(os.path.join(assets_dir, path)):
            return send_from_directory(assets_dir, path)
        return jsonify({'error': 'Not found'}), 404

    @app.route('/static/<path:path>')
    def static_files(path):
        """兼容旧版 static 目录的静态文件访问。"""
        static_dir = os.path.join(frontend_dist, 'static')
        if os.path.exists(os.path.join(static_dir, path)):
            return send_from_directory(static_dir, path)
        return jsonify({'error': 'Not found'}), 404

    @app.route('/api/<path:path>')
    def api_not_found(path):
        """未知 API 路径统一返回 JSON 404。"""
        return jsonify({'error': '接口不存在'}), 404

    @app.route('/<path:path>')
    def frontend_routes(path):
        """把非 API 路径交给前端 SPA 路由。"""
        index_path = os.path.join(frontend_dist, 'index.html')
        if os.path.exists(index_path):
            return send_file(index_path)
        return jsonify({'error': 'Not found'}), 404
```

根目录 `app.py` 改为薄入口：

```python
"""开发与 waitress 启动入口。"""

import os

from backend.app import create_app
from backend.config import DEBUG

app = create_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.getenv('APP_PORT', '5001')), debug=DEBUG)
```

`pytest.ini`：

```ini
[pytest]
testpaths = tests
pythonpath = .
addopts = -ra
```

- [ ] **Step 5: 写测试夹具**

`tests/__init__.py` 为空文件。

`tests/conftest.py`：

```python
"""pytest 公共夹具：独立测试库、事务回滚、用户与登录。"""

import os

import pymysql
import pytest
from sqlalchemy import text

from backend.app import create_app
from backend.config import DATASHARE_DB_BIND, DB_CONFIG
from backend.extensions import db
from backend.models.user import User
from backend.utils.auth import hash_password
from backend.utils.db import build_mysql_uri

TEST_SYSTEM_DB = os.getenv('TEST_DB_NAME', 'ds_system_test')
TEST_DATA_DB = os.getenv('TEST_DATA_DB_NAME', 'ds_data_test')
TEST_PASSWORD = 'TestPass123'


def _server_connection():
    """建立不指定数据库的 MySQL 连接，用于建测试库。"""
    return pymysql.connect(
        host=DB_CONFIG['host'],
        port=DB_CONFIG['port'],
        user=DB_CONFIG['user'],
        password=DB_CONFIG['password'],
        charset='utf8mb4',
        autocommit=True,
    )


def _mysql_uri(database):
    """拼装测试库连接串。"""
    return build_mysql_uri(dict(DB_CONFIG, database=database))


@pytest.fixture(scope='session', autouse=True)
def prepare_databases():
    """会话开始时创建两个测试库。"""
    connection = _server_connection()
    try:
        with connection.cursor() as cursor:
            for name in (TEST_SYSTEM_DB, TEST_DATA_DB):
                cursor.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{name}` "
                    "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
                )
    finally:
        connection.close()


@pytest.fixture(scope='session')
def app(prepare_databases):
    """创建测试应用，并重建全部系统表。"""
    application = create_app({
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': _mysql_uri(TEST_SYSTEM_DB),
        'SQLALCHEMY_BINDS': {DATASHARE_DB_BIND: _mysql_uri(TEST_DATA_DB)},
        'JWT_SECRET_KEY': 'test-secret',
        'JWT_ACCESS_TOKEN_EXPIRES': 3600,
    })
    with application.app_context():
        import backend.models  # noqa: F401  确保模型已注册

        db.drop_all()
        db.create_all()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def db_session(app):
    """每个用例使用独立事务，结束后整体回滚。"""
    with app.app_context():
        connection = db.engine.connect()
        transaction = connection.begin()
        db.session.remove()
        db.session.configure(
            bind=connection,
            join_transaction_mode='create_savepoint',
        )
        try:
            yield db.session
        finally:
            db.session.remove()
            transaction.rollback()
            connection.close()
            db.session.configure(
                bind=None,
                join_transaction_mode='conditional_savepoint',
            )


@pytest.fixture()
def client(app, db_session):
    """测试客户端，与 db_session 共享同一事务。"""
    return app.test_client()


@pytest.fixture()
def make_user(db_session):
    """创建测试用户，默认状态为 active。"""

    def _make(username='alice', role='user', status='active', password=TEST_PASSWORD,
              must_change_password=False):
        user = User(
            username=username,
            password_hash=hash_password(password),
            role=role,
            status=status,
            must_change_password=must_change_password,
        )
        db_session.add(user)
        db_session.flush()
        return user

    return _make


@pytest.fixture()
def login(client, make_user):
    """登录并返回 Authorization 头。"""

    def _login(user=None, password=TEST_PASSWORD):
        if user is None:
            user = make_user()
        response = client.post(
            '/api/auth/login',
            json={'username': user.username, 'password': password},
        )
        assert response.status_code == 200, response.get_json()
        token = response.get_json()['access_token']
        return {'Authorization': f'Bearer {token}'}

    return _login
```

- [ ] **Step 6: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_app_factory.py -v
```

预期：3 passed。

- [ ] **Step 7: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过；若旧模块因配置变化报错，记录到任务备注，不修改无关业务。

---

### Task 2: 双库配置与核心模型

**Files:**
- Modify: `backend/config.py`
- Modify: `backend/models/user.py`
- Modify: `backend/models/__init__.py`
- Modify: `backend/routes/auth.py`（仅修正 `online/offline` 状态写入与状态拦截）
- Create: `backend/models/node.py`
- Create: `backend/models/acl.py`
- Create: `backend/models/audit.py`
- Create: `backend/models/user_group.py`
- Create: `tests/helpers.py`
- Create: `tests/test_models.py`
- Modify: `.env.example`

**Interfaces:**
- Produces: `Node`、`NodeAcl`、`UserGroup`、`UserGroupMember`、`AuditLog`
- Produces: 常量 `NODE_CATEGORY='category'`、`NODE_TABLE='table'`、`NODE_DOCUMENT='document'`
- Produces: `User.status ∈ {pending, active, disabled}`，`User.must_change_password: bool`

- [ ] **Step 1: 写失败的模型测试**

`tests/test_models.py`：

```python
"""核心模型默认值、约束与关系测试。"""

import pytest
from sqlalchemy.exc import IntegrityError

from backend.models.acl import NodeAcl
from backend.models.audit import AuditLog
from backend.models.node import Node
from backend.models.user import User


def test_user_defaults_to_pending(db_session):
    """新用户默认待审核，且不强制改密。"""
    user = User(username='newbie', password_hash='x')
    db_session.add(user)
    db_session.flush()

    assert user.status == 'pending'
    assert user.must_change_password is False


def test_node_stores_path_and_depth(db_session):
    """节点可以保存物化路径与层级。"""
    node = Node(
        parent_id=None,
        node_type='category',
        name='重点人库',
        path='/1/',
        depth=1,
        sort_order=0,
    )
    db_session.add(node)
    db_session.flush()

    assert node.id is not None
    assert node.path == '/1/'
    assert node.is_confidential is False


def test_node_acl_unique_principal(db_session):
    """同一节点上的同一主体只能有一条 ACL。"""
    node = Node(node_type='category', name='A', path='/1/', depth=1, sort_order=0)
    db_session.add(node)
    db_session.flush()
    db_session.add(NodeAcl(
        node_id=node.id, principal_type='user', principal_id=10, permission='view'
    ))
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(NodeAcl(
                node_id=node.id, principal_type='user', principal_id=10, permission='edit'
            ))
            db_session.flush()


def test_audit_log_keeps_json_detail(db_session):
    """审计日志的 detail 字段可以保存并读回 JSON。"""
    log = AuditLog(
        action='node.create',
        target_type='node',
        target_id=1,
        target_name='A',
        detail={'batch_id': 'abc', 'count': 2},
    )
    db_session.add(log)
    db_session.flush()
    db_session.expire_all()

    assert log.detail['count'] == 2
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_models.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.models.acl'`。

- [ ] **Step 3: 修改配置为双库**

`backend/config.py` 关键改动：

```python
# 数据库配置（系统库）
DB_CONFIG = {
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', 'root'),
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', '3306')),
    'database': os.getenv('DB_NAME', 'ds_system'),
}

# 物理数据表库配置
DATASHARE_DB_CONFIG = {
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', 'root'),
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', '3306')),
    'database': os.getenv('DATASHARE_DB_NAME', 'ds_data'),
}

# 绑定名沿用 datashare，第二阶段重写资料表模块后再改名
DATASHARE_DB_BIND = os.getenv('DATASHARE_DB_BIND', 'data')
```

`.env.example` 同步把 `DB_NAME` 改为 `ds_system`、`DATASHARE_DB_NAME` 改为 `ds_data`，并新增：

```text
ADMIN_INIT_PASSWORD=Admin123456
```

- [ ] **Step 4: 改造用户模型**

`backend/models/user.py`：

```python
"""
用户模型
"""

from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Enum, Integer, String

from ..extensions import db


class User(db.Model):
    """用户表模型。"""

    __tablename__ = 'users'
    __table_args__ = {'comment': '用户表'}

    id = Column(Integer, primary_key=True, autoincrement=True, comment='用户主键')
    username = Column(String(50), unique=True, nullable=False, comment='登录用户名，唯一')
    password_hash = Column(String(255), nullable=False, comment='密码哈希（werkzeug）')
    email = Column(String(100), unique=True, comment='邮箱，唯一，可空')
    role = Column(
        Enum('admin', 'user'), default='user', nullable=False,
        comment='全局角色：admin 管理员 / user 普通用户',
    )
    status = Column(
        Enum('pending', 'active', 'disabled', name='user_status'),
        default='pending',
        nullable=False,
        comment='账号状态：pending 待审核 / active 正常 / disabled 停用',
    )
    must_change_password = Column(
        Boolean, default=False, nullable=False, comment='是否强制首次登录改密'
    )
    jwt_token_identifier = Column(
        String(255), nullable=True, comment='当前有效令牌标识，用于单点登录校验'
    )
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    updated_at = Column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False,
        comment='更新时间',
    )

    files = db.relationship('File', backref='user', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f"<User {self.username} ({self.role})>"
```

- [ ] **Step 5: 新增节点、ACL、审计、用户组模型**

`backend/models/node.py`：

```python
"""统一节点树模型。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
)

from ..extensions import db

NODE_CATEGORY = 'category'
NODE_TABLE = 'table'
NODE_DOCUMENT = 'document'


class Node(db.Model):
    """统一树节点：分类、资料表、文档共用一张表。"""

    __tablename__ = 'nodes'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='节点主键')
    parent_id = Column(
        BigInteger,
        ForeignKey('nodes.id', ondelete='CASCADE'),
        nullable=True,
        index=True,
        comment='父节点 ID，根节点为空',
    )
    node_type = Column(
        Enum(NODE_CATEGORY, NODE_TABLE, NODE_DOCUMENT, name='node_type'),
        nullable=False,
        comment='节点类型：category 分类 / table 资料表 / document 文档',
    )
    name = Column(String(255), nullable=False, comment='显示名称')
    path = Column(
        String(512), nullable=False, default='', comment='物化路径，如 /1/5/9/'
    )
    depth = Column(SmallInteger, nullable=False, default=1, comment='层级，根节点为 1')
    sort_order = Column(Integer, nullable=False, default=0, comment='同级排序号')
    is_confidential = Column(
        Boolean, nullable=False, default=False, comment='是否保密节点'
    )
    deleted_at = Column(DateTime, nullable=True, comment='软删除时间')
    delete_batch_id = Column(String(32), nullable=True, comment='同批删除批次号')
    created_by = Column(BigInteger, nullable=True, comment='创建人用户 ID')
    updated_by = Column(BigInteger, nullable=True, comment='最后修改人用户 ID')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    updated_at = Column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False,
        comment='更新时间',
    )

    __table_args__ = (
        Index('ix_nodes_parent_sort', 'parent_id', 'sort_order'),
        Index('ix_nodes_path', 'path'),
        Index('ix_nodes_deleted_batch', 'deleted_at', 'delete_batch_id'),
        {'comment': '统一节点树（分类/资料表/文档）'},
    )

    def __repr__(self):
        return f"<Node {self.id} {self.node_type} {self.name}>"
```

`backend/models/acl.py`：

```python
"""节点 ACL 模型。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    UniqueConstraint,
)

from ..extensions import db


class NodeAcl(db.Model):
    """节点上的直接授权记录，继承关系由服务层沿父链计算。"""

    __tablename__ = 'node_acl'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='授权主键')
    node_id = Column(
        BigInteger,
        ForeignKey('nodes.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
        comment='被授权节点 ID',
    )
    principal_type = Column(
        Enum('user', 'group', name='principal_type'),
        nullable=False,
        comment='授权主体类型：user 用户 / group 用户组',
    )
    principal_id = Column(BigInteger, nullable=False, comment='授权主体 ID')
    permission = Column(
        Enum('view', 'edit', 'manage', name='permission_level'),
        nullable=False,
        comment='权限档位：view 只读 / edit 可编辑 / manage 可管理',
    )
    granted_by = Column(BigInteger, nullable=True, comment='授权人用户 ID')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    updated_at = Column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False,
        comment='更新时间',
    )

    __table_args__ = (
        UniqueConstraint(
            'node_id', 'principal_type', 'principal_id',
            name='uq_node_acl_principal',
        ),
        Index('ix_node_acl_lookup', 'node_id', 'principal_type', 'principal_id'),
        {'comment': '节点直接授权表'},
    )

    def __repr__(self):
        return (
            f"<NodeAcl node={self.node_id} "
            f"{self.principal_type}:{self.principal_id}={self.permission}>"
        )
```

`backend/models/audit.py`：

```python
"""审计日志模型。"""

from datetime import datetime

from sqlalchemy import BigInteger, Column, DateTime, Index, JSON, String

from ..extensions import db


class AuditLog(db.Model):
    """记录写操作与导出/下载行为。"""

    __tablename__ = 'audit_logs'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='日志主键')
    user_id = Column(BigInteger, nullable=True, comment='操作人用户 ID')
    username = Column(String(50), nullable=True, comment='操作人用户名快照')
    action = Column(String(64), nullable=False, comment='动作标识，如 node.create')
    target_type = Column(String(32), nullable=True, comment='对象类型，如 node/user/table')
    target_id = Column(BigInteger, nullable=True, comment='对象主键')
    target_name = Column(String(255), nullable=True, comment='对象名称快照')
    detail = Column(JSON, nullable=True, comment='附加信息 JSON')
    ip = Column(String(45), nullable=True, comment='客户端 IP')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='操作时间')

    __table_args__ = (
        Index('ix_audit_created', 'created_at'),
        Index('ix_audit_user_created', 'user_id', 'created_at'),
        Index('ix_audit_target', 'target_type', 'target_id'),
        {'comment': '审计日志表'},
    )

    def __repr__(self):
        return f"<AuditLog {self.action} {self.target_type}:{self.target_id}>"
```

`backend/models/user_group.py`：

```python
"""用户组与成员模型。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
)

from ..extensions import db


class UserGroup(db.Model):
    """用户组，仅用于授权，不承载管理角色。"""

    __tablename__ = 'user_groups'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='用户组主键')
    name = Column(String(50), unique=True, nullable=False, comment='组名，全库唯一')
    description = Column(String(255), nullable=True, comment='组说明')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')

    __table_args__ = ({'comment': '用户组表'},)


class UserGroupMember(db.Model):
    """用户组成员关系。"""

    __tablename__ = 'user_group_members'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='成员关系主键')
    group_id = Column(
        BigInteger,
        ForeignKey('user_groups.id', ondelete='CASCADE'),
        nullable=False,
        comment='用户组 ID',
    )
    user_id = Column(
        BigInteger,
        ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        comment='用户 ID',
    )

    __table_args__ = (
        UniqueConstraint('group_id', 'user_id', name='uq_group_member'),
        {'comment': '用户组成员关系表'},
    )
```

`backend/models/__init__.py`：

```python
"""数据库模型统一导出。"""

from .user import User
from .file import File
from .data_share import TableMetadata, TableAccess
from .user_group import UserGroup, UserGroupMember
from .node import Node, NODE_CATEGORY, NODE_TABLE, NODE_DOCUMENT
from .acl import NodeAcl
from .audit import AuditLog

__all__ = [
    'User', 'File', 'TableMetadata', 'TableAccess',
    'UserGroup', 'UserGroupMember',
    'Node', 'NODE_CATEGORY', 'NODE_TABLE', 'NODE_DOCUMENT',
    'NodeAcl', 'AuditLog',
]
```

- [ ] **Step 6: 修正旧认证路由的状态写入**

`backend/routes/auth.py` 中删除 `user.status = 'online'` 与 `user.status = 'offline'`，登录时增加：

```python
if user.status == 'pending':
    return jsonify({'error': '账号待审核，请联系管理员'}), 403
if user.status == 'disabled':
    return jsonify({'error': '账号已停用'}), 403
```

登录成功后只更新 `jwt_token_identifier`，登出只清空 `jwt_token_identifier`。

同时在 `backend/utils/auth.py` 追加当前用户辅助函数（后续所有路由统一使用）：

```python
from flask import g

from ..errors import ApiError


def get_current_user():
    """
    获取当前 JWT 用户，并在请求内缓存。

    Returns:
        User: 当前登录用户。

    Raises:
        ApiError: 身份缺失或用户不存在。
    """
    if 'current_user' not in g:
        identity = get_jwt_identity()
        user = db.session.get(User, int(identity)) if identity else None
        if user is None:
            raise ApiError('用户不存在', 401)
        g.current_user = user
    return g.current_user
```

- [ ] **Step 7: 写节点/ACL 测试辅助**

`tests/helpers.py`：

```python
"""服务层测试的数据构造辅助。"""

from backend.models.acl import NodeAcl
from backend.models.node import Node


def create_node(db_session, name='节点', node_type='category', parent=None,
                is_confidential=False):
    """直接写入节点并补齐物化路径，供权限与树测试使用。"""
    node = Node(
        parent_id=parent.id if parent else None,
        node_type=node_type,
        name=name,
        path='',
        depth=(parent.depth + 1) if parent else 1,
        sort_order=0,
        is_confidential=is_confidential,
    )
    db_session.add(node)
    db_session.flush()
    node.path = f"{parent.path if parent else '/'}{node.id}/"
    db_session.flush()
    return node


def grant(db_session, node, principal_id, permission, principal_type='user',
          granted_by=1):
    """给节点写入一条直接授权。"""
    acl = NodeAcl(
        node_id=node.id,
        principal_type=principal_type,
        principal_id=principal_id,
        permission=permission,
        granted_by=granted_by,
    )
    db_session.add(acl)
    db_session.flush()
    return acl
```

- [ ] **Step 8: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_models.py -v
```

预期：4 passed。

- [ ] **Step 9: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。若 `data.py` 的旧表与新模型冲突，只记录，不在此任务修业务。

---

### Task 3: 审计服务与查询接口

**Files:**
- Create: `backend/services/__init__.py`
- Create: `backend/services/audit.py`
- Create: `backend/routes/audit.py`
- Create: `tests/test_audit.py`
- Modify: `backend/app.py`（注册审计蓝图）

**Interfaces:**
- Produces: `record_audit(action, target_type=None, target_id=None, target_name=None, detail=None, user=None, ip=None) -> AuditLog | None`
- Produces: `GET /api/admin/audit-logs?page=1&page_size=20&action=&target_type=&user_id=&start=&end=`
- Produces: `query_audit_logs(page, page_size, action=None, target_type=None, user_id=None, start=None, end=None) -> tuple[list[AuditLog], int]`

- [ ] **Step 1: 写失败的审计测试**

`tests/test_audit.py`：

```python
"""审计日志写入与查询接口测试。"""

from backend.models.audit import AuditLog
from backend.services.audit import record_audit


def test_record_audit_persists_actor_and_ip(app, db_session, make_user):
    """审计写入应记录操作人、动作、对象与 IP。"""
    user = make_user('auditor', role='admin')

    with app.test_request_context('/api/nodes', headers={'X-Forwarded-For': '10.0.0.8'}):
        record_audit(
            'node.create',
            target_type='node',
            target_id=1,
            target_name='重点人库',
            detail={'parent_id': None},
            user=user,
        )
        db_session.commit()

    log = AuditLog.query.one()
    assert log.user_id == user.id
    assert log.username == 'auditor'
    assert log.action == 'node.create'
    assert log.ip == '10.0.0.8'
    assert log.detail == {'parent_id': None}


def test_audit_logs_requires_admin(client, login, make_user):
    """普通用户不能查看审计日志。"""
    user = make_user('bob')
    headers = login(user)

    response = client.get('/api/admin/audit-logs', headers=headers)

    assert response.status_code == 403


def test_audit_logs_filters_by_action(client, login, make_user, db_session):
    """审计查询支持按动作过滤并分页返回。"""
    admin = make_user('admin', role='admin')
    db_session.add_all([
        AuditLog(action='node.create', target_type='node', target_name='A'),
        AuditLog(action='node.delete', target_type='node', target_name='A'),
    ])
    db_session.flush()
    headers = login(admin)

    response = client.get(
        '/api/admin/audit-logs?action=node.create',
        headers=headers,
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload['total'] == 1
    assert payload['items'][0]['action'] == 'node.create'
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_audit.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.audit'`。

- [ ] **Step 3: 实现审计服务**

`backend/services/__init__.py` 为空文件。

`backend/services/audit.py`：

```python
"""审计日志写入与查询服务。"""

from datetime import datetime

from flask import current_app, has_request_context, request

from ..extensions import db
from ..models.audit import AuditLog


def _request_ip():
    """从请求头或连接信息中取客户端 IP。"""
    if not has_request_context():
        return None
    forwarded = request.headers.get('X-Forwarded-For')
    if forwarded:
        return forwarded.split(',')[0].strip()[:45]
    return (request.remote_addr or '')[:45] or None


def record_audit(action, target_type=None, target_id=None, target_name=None,
                 detail=None, user=None, ip=None):
    """
    写入一条审计日志。

    Args:
        action: 动作标识，如 node.create。
        target_type: 对象类型，如 node、user。
        target_id: 对象主键。
        target_name: 对象名称快照。
        detail: 额外 JSON 信息。
        user: 操作人 User 对象，可为空（登录失败场景）。
        ip: 客户端 IP，缺省时从请求读取。

    Returns:
        AuditLog | None: 成功返回日志对象，失败返回 None。
    """
    try:
        log = AuditLog(
            user_id=user.id if user else None,
            username=user.username if user else None,
            action=action,
            target_type=target_type,
            target_id=target_id,
            target_name=target_name,
            detail=detail,
            ip=ip or _request_ip(),
        )
        with db.session.begin_nested():
            db.session.add(log)
        return log
    except Exception:
        current_app.logger.exception('审计日志写入失败: %s', action)
        return None


def query_audit_logs(page=1, page_size=20, action=None, target_type=None,
                     user_id=None, start=None, end=None):
    """
    分页查询审计日志。

    Args:
        page: 页码，从 1 开始。
        page_size: 每页条数，最大 100。
        action: 动作过滤。
        target_type: 对象类型过滤。
        user_id: 操作人过滤。
        start: 起始时间（datetime）。
        end: 结束时间（datetime）。

    Returns:
        tuple[list[AuditLog], int]: 当前页数据与总条数。
    """
    page = max(int(page or 1), 1)
    page_size = min(max(int(page_size or 20), 1), 100)
    query = AuditLog.query
    if action:
        query = query.filter(AuditLog.action == action)
    if target_type:
        query = query.filter(AuditLog.target_type == target_type)
    if user_id:
        query = query.filter(AuditLog.user_id == int(user_id))
    if start:
        query = query.filter(AuditLog.created_at >= start)
    if end:
        query = query.filter(AuditLog.created_at <= end)

    total = query.count()
    items = (
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def parse_datetime(value):
    """把 ISO 日期或日期时间字符串解析为 datetime。"""
    if not value:
        return None
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d'):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None
```

- [ ] **Step 4: 实现审计查询路由**

`backend/routes/audit.py`：

```python
"""审计日志查询接口。"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..services.audit import parse_datetime, query_audit_logs
from ..utils.auth import get_current_user

bp = Blueprint('audit', __name__, url_prefix='/api/admin/audit-logs')


@bp.route('', methods=['GET'], strict_slashes=False)
@jwt_required()
def list_audit_logs():
    """管理员分页查询审计日志。"""
    user = get_current_user()
    if user.role != 'admin':
        return jsonify({'error': '只有管理员可以查看审计日志'}), 403

    items, total = query_audit_logs(
        page=request.args.get('page', 1),
        page_size=request.args.get('page_size', 20),
        action=request.args.get('action'),
        target_type=request.args.get('target_type'),
        user_id=request.args.get('user_id'),
        start=parse_datetime(request.args.get('start')),
        end=parse_datetime(request.args.get('end')),
    )
    return jsonify({
        'total': total,
        'page': int(request.args.get('page', 1)),
        'page_size': int(request.args.get('page_size', 20)),
        'items': [{
            'id': item.id,
            'user_id': item.user_id,
            'username': item.username,
            'action': item.action,
            'target_type': item.target_type,
            'target_id': item.target_id,
            'target_name': item.target_name,
            'detail': item.detail,
            'ip': item.ip,
            'created_at': item.created_at.isoformat(),
        } for item in items],
    }), 200
```

在 `backend/app.py` 的 `_register_blueprints` 中增加：

```python
from .routes.audit import bp as audit_bp

app.register_blueprint(audit_bp)
```

- [ ] **Step 5: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_audit.py -v
```

预期：3 passed。

- [ ] **Step 6: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 4: 账号状态、审核与认证改造

**Files:**
- Modify: `backend/utils/auth.py`
- Modify: `backend/routes/auth.py`
- Create: `backend/routes/admin_users.py`
- Create: `tests/test_auth.py`
- Modify: `backend/app.py`（注册 `admin_users` 蓝图）

**Interfaces:**
- Produces: `validate_password_strength(password: str) -> None`（不合规抛 `ValueError`）
- Produces: `get_current_user() -> User`
- Produces: `POST /api/auth/change-password`
- Produces: `GET/POST /api/admin/users`、`PUT /api/admin/users/<id>`

- [ ] **Step 1: 写失败的认证测试**

`tests/test_auth.py`：

```python
"""注册审核、登录状态与密码策略测试。"""

from backend.models.user import User


def test_register_rejects_weak_password(client):
    """密码不足 8 位或缺少字母/数字时拒绝注册。"""
    for password in ('abc123', 'abcdefgh', '12345678'):
        response = client.post('/api/auth/register', json={
            'username': f'user_{password}',
            'password': password,
        })
        assert response.status_code == 400
        assert '密码' in response.get_json()['error']


def test_register_creates_pending_user_then_login_forbidden(client, db_session):
    """注册成功落库为 pending，登录返回 403。"""
    response = client.post('/api/auth/register', json={
        'username': 'newbie',
        'password': 'Abc12345',
    })
    assert response.status_code == 201
    user = User.query.filter_by(username='newbie').one()
    assert user.status == 'pending'

    login = client.post('/api/auth/login', json={
        'username': 'newbie',
        'password': 'Abc12345',
    })
    assert login.status_code == 403
    assert login.get_json()['error'] == '账号待审核，请联系管理员'


def test_admin_approves_user_then_user_can_login(
    client, login, make_user, db_session
):
    """管理员审核通过后，用户可正常登录。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    pending = make_user('pending_user', status='pending')

    response = client.put(
        f'/api/admin/users/{pending.id}',
        json={'status': 'active'},
        headers=headers,
    )
    assert response.status_code == 200

    login_response = client.post('/api/auth/login', json={
        'username': 'pending_user',
        'password': 'TestPass123',
    })
    assert login_response.status_code == 200
    assert login_response.get_json()['user']['must_change_password'] is False


def test_disabled_user_cannot_login(client, make_user):
    """停用账号登录返回 403。"""
    make_user('disabled_user', status='disabled')

    response = client.post('/api/auth/login', json={
        'username': 'disabled_user',
        'password': 'TestPass123',
    })

    assert response.status_code == 403
    assert response.get_json()['error'] == '账号已停用'


def test_change_password_clears_must_change_flag(
    client, login, make_user, db_session
):
    """修改密码后清除强制改密标记，并可用新密码登录。"""
    user = make_user('needs_change', must_change_password=True)
    headers = login(user)

    response = client.post('/api/auth/change-password', json={
        'old_password': 'TestPass123',
        'new_password': 'NewPass123',
    }, headers=headers)

    assert response.status_code == 200
    db_session.expire_all()
    assert user.must_change_password is False


def test_admin_reset_password_returns_temporary_password(
    client, login, make_user, db_session
):
    """管理员重置密码后返回一次性临时密码，并强制首次登录改密。"""
    admin = make_user('admin', role='admin')
    target = make_user('target_user')
    headers = login(admin)

    response = client.put(
        f'/api/admin/users/{target.id}',
        json={'reset_password': True},
        headers=headers,
    )

    assert response.status_code == 200
    temporary = response.get_json()['temporary_password']
    assert temporary
    db_session.expire_all()
    assert target.must_change_password is True
    assert target.jwt_token_identifier is None
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_auth.py -v
```

预期：注册弱密码返回 201 或改密接口 404，说明策略尚未实现。

- [ ] **Step 3: 在认证工具中增加密码策略**

`backend/utils/auth.py` 追加（保留原有函数）：

```python
import re


def validate_password_strength(password):
    """
    校验密码强度。

    Args:
        password: 原始密码。

    Raises:
        ValueError: 长度不足 8 位，或未同时包含字母与数字。
    """
    if not password or len(password) < 8:
        raise ValueError('密码至少 8 位，且必须同时包含字母和数字')
    if not re.search(r'[A-Za-z]', password) or not re.search(r'\d', password):
        raise ValueError('密码至少 8 位，且必须同时包含字母和数字')
```

注意：`get_current_user` 已在 Task 2 加入，本步骤不重复定义。

- [ ] **Step 4: 重写认证路由**

`backend/routes/auth.py`：

```python
"""认证相关路由。"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..models.user import User
from ..services.audit import record_audit
from ..utils.auth import (
    create_jwt_token,
    get_current_user,
    hash_password,
    validate_password_strength,
    verify_password,
)

bp = Blueprint('auth', __name__, url_prefix='/api/auth')


@bp.route('/health', methods=['GET'], strict_slashes=False)
def health_check():
    """健康检查端点。"""
    return jsonify({'status': 'healthy', 'service': 'ds-system'}), 200


@bp.route('/register', methods=['POST'], strict_slashes=False)
def register():
    """自助注册，落库状态固定为 pending。"""
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    email = (data.get('email') or '').strip() or None

    if not username:
        return jsonify({'error': '用户名不能为空'}), 400
    if len(username) > 50:
        return jsonify({'error': '用户名不能超过 50 个字符'}), 400
    try:
        validate_password_strength(password)
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({'error': '用户名已存在'}), 400
    if email and User.query.filter_by(email=email).first():
        return jsonify({'error': '邮箱已存在'}), 400

    user = User(
        username=username,
        password_hash=hash_password(password),
        email=email,
        role='user',
        status='pending',
    )
    db.session.add(user)
    db.session.flush()
    record_audit(
        'auth.register',
        target_type='user',
        target_id=user.id,
        target_name=user.username,
        user=user,
    )
    db.session.commit()
    return jsonify({
        'message': '注册成功，请等待管理员审核',
        'user': {'id': user.id, 'username': user.username, 'status': user.status},
    }), 201


@bp.route('/login', methods=['POST'], strict_slashes=False)
def login():
    """账号密码登录，待审核与停用账号拒绝。"""
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    user = User.query.filter_by(username=username).first()

    if not user or not verify_password(user.password_hash, password):
        record_audit(
            'auth.login_failed',
            target_type='user',
            target_name=username or None,
            detail={'reason': 'bad_credentials'},
        )
        db.session.commit()
        return jsonify({'error': '用户名或密码错误'}), 401
    if user.status == 'pending':
        return jsonify({'error': '账号待审核，请联系管理员'}), 403
    if user.status == 'disabled':
        return jsonify({'error': '账号已停用'}), 403

    access_token, token_identifier = create_jwt_token(user.id)
    user.jwt_token_identifier = token_identifier
    record_audit(
        'auth.login',
        target_type='user',
        target_id=user.id,
        target_name=user.username,
        user=user,
    )
    db.session.commit()
    return jsonify({
        'access_token': access_token,
        'user': {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'role': user.role,
            'status': user.status,
            'must_change_password': user.must_change_password,
        },
    }), 200


@bp.route('/logout', methods=['POST'], strict_slashes=False)
@jwt_required()
def logout():
    """登出并清除单点登录标识。"""
    user = get_current_user()
    user.jwt_token_identifier = None
    record_audit(
        'auth.logout',
        target_type='user',
        target_id=user.id,
        target_name=user.username,
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '登出成功'}), 200


@bp.route('/me', methods=['GET'], strict_slashes=False)
@jwt_required()
def get_current_user_info():
    """返回当前登录用户信息。"""
    user = get_current_user()
    return jsonify({'user': {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'role': user.role,
        'status': user.status,
        'must_change_password': user.must_change_password,
    }}), 200


@bp.route('/change-password', methods=['POST'], strict_slashes=False)
@jwt_required()
def change_password():
    """用户修改自己的密码。"""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    old_password = data.get('old_password') or ''
    new_password = data.get('new_password') or ''

    if not verify_password(user.password_hash, old_password):
        return jsonify({'error': '原密码不正确'}), 400
    try:
        validate_password_strength(new_password)
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400

    user.password_hash = hash_password(new_password)
    user.must_change_password = False
    record_audit(
        'auth.change_password',
        target_type='user',
        target_id=user.id,
        target_name=user.username,
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '密码修改成功'}), 200
```

- [ ] **Step 5: 实现管理员用户接口**

`backend/routes/admin_users.py`：

```python
"""管理员用户管理接口。"""

import secrets

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models.user import User
from ..services.audit import record_audit
from ..utils.auth import (
    get_current_user,
    hash_password,
    validate_password_strength,
)

bp = Blueprint('admin_users', __name__, url_prefix='/api/admin/users')


def _require_admin():
    """返回当前管理员，非管理员抛 403。"""
    user = get_current_user()
    if user.role != 'admin':
        raise ApiError('只有管理员可以管理用户', 403)
    return user


@bp.route('', methods=['GET'], strict_slashes=False)
@jwt_required()
def list_users():
    """管理员查看全部用户。"""
    _require_admin()
    users = User.query.order_by(User.id.asc()).all()
    return jsonify({'users': [{
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'role': user.role,
        'status': user.status,
        'must_change_password': user.must_change_password,
        'created_at': user.created_at.isoformat(),
    } for user in users]}), 200


@bp.route('', methods=['POST'], strict_slashes=False)
@jwt_required()
def create_user():
    """管理员直接创建账号。"""
    admin = _require_admin()
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    email = (data.get('email') or '').strip() or None

    if not username:
        return jsonify({'error': '用户名不能为空'}), 400
    try:
        validate_password_strength(password)
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({'error': '用户名已存在'}), 400

    user = User(
        username=username,
        password_hash=hash_password(password),
        email=email,
        role=data.get('role', 'user'),
        status='active',
    )
    db.session.add(user)
    db.session.flush()
    record_audit(
        'user.create',
        target_type='user',
        target_id=user.id,
        target_name=user.username,
        user=admin,
    )
    db.session.commit()
    return jsonify({'user': {'id': user.id, 'username': user.username}}), 201


@bp.route('/<int:user_id>', methods=['PUT'], strict_slashes=False)
@jwt_required()
def update_user(user_id):
    """审核、停用、启用、改角色或重置密码。"""
    admin = _require_admin()
    target = db.session.get(User, user_id)
    if target is None:
        return jsonify({'error': '用户不存在'}), 404

    data = request.get_json(silent=True) or {}
    temporary_password = None
    if 'status' in data:
        if data['status'] not in ('pending', 'active', 'disabled'):
            return jsonify({'error': '账号状态不合法'}), 400
        target.status = data['status']
        if target.status != 'active':
            target.jwt_token_identifier = None
    if 'role' in data:
        if data['role'] not in ('admin', 'user'):
            return jsonify({'error': '角色不合法'}), 400
        target.role = data['role']
    if data.get('reset_password'):
        temporary_password = f'Tmp{secrets.randbelow(900000) + 100000}ab'
        target.password_hash = hash_password(temporary_password)
        target.must_change_password = True
        target.jwt_token_identifier = None

    record_audit(
        'user.update',
        target_type='user',
        target_id=target.id,
        target_name=target.username,
        detail={'fields': sorted(data.keys())},
        user=admin,
    )
    db.session.commit()
    payload = {'message': '用户信息已更新'}
    if temporary_password:
        payload['temporary_password'] = temporary_password
    return jsonify(payload), 200
```

在 `backend/app.py` 的 `_register_blueprints` 中注册：

```python
from .routes.admin_users import bp as admin_users_bp

app.register_blueprint(admin_users_bp)
```

- [ ] **Step 6: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_auth.py -v
```

预期：6 passed。

- [ ] **Step 7: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 5: ACL 有效权限内核

**Files:**
- Create: `backend/services/acl.py`
- Create: `tests/test_acl.py`

**Interfaces:**
- Produces: `PERMISSION_LEVELS = {'view': 1, 'edit': 2, 'manage': 3}`
- Produces: `max_permission(*permissions) -> str | None`
- Produces: `permission_at_least(actual, required) -> bool`
- Produces: `effective_permission(user, node, include_deleted=False) -> str | None`
- Produces: `effective_permission_map(user, nodes, include_deleted=False) -> dict[int, str | None]`
- Produces: `direct_permission_map(user_id, group_ids, node_ids) -> dict[int, str]`

- [ ] **Step 1: 写失败的 ACL 测试**

`tests/test_acl.py`：

```python
"""ACL 继承、组并集、移动后重算测试。"""

from backend.services.acl import effective_permission, effective_permission_map
from tests.helpers import create_node, grant


def test_direct_grant_is_visible(db_session, make_user):
    """节点上的直接授权立即生效。"""
    user = make_user('alice')
    node = create_node(db_session, '项目A')
    grant(db_session, node, user.id, 'view')

    assert effective_permission(user, node) == 'view'


def test_permission_inherits_to_descendants(db_session, make_user):
    """父分类授权会向整棵子树继承。"""
    user = make_user('alice')
    parent = create_node(db_session, '项目A')
    child = create_node(db_session, '子分类', parent=parent)
    grandchild = create_node(db_session, '文档', 'document', parent=child)
    grant(db_session, parent, user.id, 'edit')

    assert effective_permission(user, child) == 'edit'
    assert effective_permission(user, grandchild) == 'edit'


def test_strongest_permission_wins(db_session, make_user):
    """祖先与自身授权取最大值，不做拒绝规则。"""
    user = make_user('alice')
    parent = create_node(db_session, '项目A')
    child = create_node(db_session, '子分类', parent=parent)
    grant(db_session, parent, user.id, 'view')
    grant(db_session, child, user.id, 'manage')

    assert effective_permission(user, child) == 'manage'


def test_user_and_group_grants_are_unioned(db_session, make_user):
    """个人授权与组授权取并集。"""
    from backend.models.user_group import UserGroup, UserGroupMember

    user = make_user('alice')
    group = UserGroup(name='项目组')
    db_session.add(group)
    db_session.flush()
    db_session.add(UserGroupMember(group_id=group.id, user_id=user.id))
    db_session.flush()
    node = create_node(db_session, '项目A')
    grant(db_session, node, user.id, 'view')
    grant(db_session, node, group.id, 'edit', principal_type='group')

    assert effective_permission(user, node) == 'edit'


def test_admin_always_has_manage(db_session, make_user):
    """管理员对所有节点隐式拥有 manage。"""
    admin = make_user('admin', role='admin')
    node = create_node(db_session, '项目A')

    assert effective_permission(admin, node) == 'manage'


def test_no_grant_returns_none(db_session, make_user):
    """没有任何授权时有效权限为空。"""
    user = make_user('alice')
    node = create_node(db_session, '项目A')

    assert effective_permission(user, node) is None


def test_deleted_node_returns_none_by_default(db_session, make_user):
    """默认不把已删除节点计入权限判断。"""
    from datetime import datetime

    user = make_user('alice')
    node = create_node(db_session, '项目A')
    grant(db_session, node, user.id, 'manage')
    node.deleted_at = datetime.now()
    db_session.flush()

    assert effective_permission(user, node) is None
    assert effective_permission(user, node, include_deleted=True) == 'manage'


def test_move_recalculates_permission_from_new_parent(db_session, make_user):
    """节点移动到新父链后，旧父链授权不再生效。"""
    user = make_user('alice')
    old_parent = create_node(db_session, '旧分类')
    new_parent = create_node(db_session, '新分类')
    child = create_node(db_session, '子分类', parent=old_parent)
    grant(db_session, old_parent, user.id, 'manage')
    assert effective_permission(user, child) == 'manage'

    child.parent_id = new_parent.id
    child.path = f'{new_parent.path}{child.id}/'
    child.depth = 2
    db_session.flush()

    assert effective_permission(user, child) is None


def test_batch_permission_map_matches_single_calculation(db_session, make_user):
    """批量权限计算与单节点计算保持一致。"""
    user = make_user('alice')
    root = create_node(db_session, '根')
    child = create_node(db_session, '子', parent=root)
    grant(db_session, root, user.id, 'view')

    result = effective_permission_map(user, [root, child])

    assert result == {root.id: 'view', child.id: 'view'}
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_acl.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.acl'`。

- [ ] **Step 3: 实现 ACL 服务**

`backend/services/acl.py`：

```python
"""节点 ACL 有效权限计算。"""

from ..extensions import db
from ..models.acl import NodeAcl
from ..models.node import Node
from ..models.user_group import UserGroupMember

PERMISSION_LEVELS = {'view': 1, 'edit': 2, 'manage': 3}


def max_permission(*permissions):
    """
    返回若干个权限中最强的一档。

    Args:
        permissions: 权限字符串，允许 None。

    Returns:
        str | None: 最强权限，全部为空时返回 None。
    """
    valid = [item for item in permissions if item in PERMISSION_LEVELS]
    if not valid:
        return None
    return max(valid, key=lambda item: PERMISSION_LEVELS[item])


def permission_at_least(actual, required):
    """
    判断实际权限是否达到要求。

    Args:
        actual: 实际权限，允许 None。
        required: 要求权限。

    Returns:
        bool: 实际权限强于或等于要求时返回 True。
    """
    if actual not in PERMISSION_LEVELS or required not in PERMISSION_LEVELS:
        return False
    return PERMISSION_LEVELS[actual] >= PERMISSION_LEVELS[required]


def ancestor_ids_from_path(path):
    """
    从物化路径解析祖先节点 ID（含自身）。

    Args:
        path: 形如 /1/5/9/ 的路径。

    Returns:
        list[int]: 从根到自身的节点 ID 列表。
    """
    return [int(item) for item in (path or '').strip('/').split('/') if item]


def group_ids_for(user_id):
    """
    查询用户所属的全部组 ID。

    Args:
        user_id: 用户主键。

    Returns:
        set[int]: 组 ID 集合。
    """
    rows = (
        db.session.query(UserGroupMember.group_id)
        .filter(UserGroupMember.user_id == user_id)
        .all()
    )
    return {row[0] for row in rows}


def is_hidden_by_confidential(node):
    """
    判断节点是否因自身或任一祖先保密而对无权限用户隐藏。

    Args:
        node: Node 对象。

    Returns:
        bool: 自身或祖先中存在保密节点时返回 True。
    """
    ids = ancestor_ids_from_path(node.path)
    if not ids:
        return bool(node.is_confidential)
    found = (
        db.session.query(Node.id)
        .filter(Node.id.in_(ids), Node.is_confidential.is_(True))
        .first()
    )
    return found is not None


def direct_permission_map(user_id, group_ids, node_ids):
    """
    批量读取用户与用户组在指定节点上的直接授权。

    Args:
        user_id: 用户主键。
        group_ids: 用户所属组 ID 集合。
        node_ids: 需要查询的节点 ID 集合。

    Returns:
        dict[int, str]: 节点 ID 到最强直接权限的映射。
    """
    if not node_ids:
        return {}

    from sqlalchemy import and_, or_

    principal_filters = [
        and_(NodeAcl.principal_type == 'user', NodeAcl.principal_id == user_id)
    ]
    principal_filters.extend(
        and_(NodeAcl.principal_type == 'group', NodeAcl.principal_id == group_id)
        for group_id in group_ids
    )
    rows = (
        db.session.query(NodeAcl.node_id, NodeAcl.permission)
        .filter(
            NodeAcl.node_id.in_(list(node_ids)),
            or_(*principal_filters),
        )
        .all()
    )
    result = {}
    for node_id, permission in rows:
        result[node_id] = max_permission(result.get(node_id), permission)
    return result


def effective_permission(user, node, include_deleted=False):
    """
    计算用户对单个节点的有效权限。

    Args:
        user: User 对象。
        node: Node 对象。
        include_deleted: 是否把已删除节点也计入。

    Returns:
        str | None: 有效权限；无权限返回 None。
    """
    if user is None or node is None:
        return None
    if user.role == 'admin':
        return 'manage'
    if node.deleted_at is not None and not include_deleted:
        return None

    node_ids = ancestor_ids_from_path(node.path)
    direct = direct_permission_map(user.id, group_ids_for(user.id), node_ids)
    return max_permission(*(direct.get(node_id) for node_id in node_ids))


def effective_permission_map(user, nodes, include_deleted=False):
    """
    批量计算多个节点的有效权限。

    Args:
        user: User 对象。
        nodes: Node 列表。
        include_deleted: 是否把已删除节点也计入。

    Returns:
        dict[int, str | None]: 节点 ID 到有效权限的映射。
    """
    nodes = [node for node in nodes if node is not None]
    if not nodes:
        return {}
    if user.role == 'admin':
        return {node.id: 'manage' for node in nodes}

    ancestor_ids = set()
    for node in nodes:
        ancestor_ids.update(ancestor_ids_from_path(node.path))
    direct = direct_permission_map(user.id, group_ids_for(user.id), ancestor_ids)

    result = {}
    for node in nodes:
        if node.deleted_at is not None and not include_deleted:
            result[node.id] = None
            continue
        ids = ancestor_ids_from_path(node.path)
        result[node.id] = max_permission(*(direct.get(node_id) for node_id in ids))
    return result
```

- [ ] **Step 4: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_acl.py -v
```

预期：9 passed。

- [ ] **Step 5: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 6: 节点树服务（创建、移动、删除、树裁剪）

**Files:**
- Create: `backend/services/nodes.py`
- Create: `tests/test_nodes.py`

**Interfaces:**
- Produces: `MAX_DEPTH = 5`、`MAX_CHILDREN = 200`
- Produces: `create_node(user, parent_id, node_type, name, is_confidential=False) -> Node`
- Produces: `rename_node(user, node, name) -> str`（返回旧名称）
- Produces: `move_node(user, node, new_parent_id, new_sort_order=None) -> Node`
- Produces: `soft_delete_subtree(user, node) -> tuple[str, int]`
- Produces: `build_tree(user, root_id=None) -> list[dict]`

- [ ] **Step 1: 写失败的节点服务测试**

`tests/test_nodes.py`：

```python
"""节点创建、层级限制、移动与树裁剪测试。"""

import pytest

from backend.errors import ApiError
from backend.models.node import Node
from backend.services.nodes import (
    MAX_CHILDREN,
    build_tree,
    create_node,
    move_node,
    rename_node,
    soft_delete_subtree,
)
from tests.helpers import create_node as raw_node
from tests.helpers import grant


def test_create_root_and_child_path(db_session, make_user):
    """根分类与子分类的 path/depth 正确生成。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '重点人库')
    child = create_node(admin, root.id, 'category', '研判报告')

    assert root.path == f'/{root.id}/'
    assert root.depth == 1
    assert child.path == f'/{root.id}/{child.id}/'
    assert child.depth == 2


def test_depth_limit(db_session, make_user):
    """超过 5 层时拒绝创建。"""
    admin = make_user('admin', role='admin')
    parent = None
    for index in range(5):
        parent = create_node(admin, parent.id if parent else None, 'category', f'L{index}')

    with pytest.raises(ApiError) as exc:
        create_node(admin, parent.id, 'category', 'L6')

    assert exc.value.status_code == 400
    assert '5 层' in exc.value.message


def test_sibling_category_name_unique(db_session, make_user):
    """同一父节点下分类名不能重复，不同父节点可以重复。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '根')
    create_node(admin, root.id, 'category', '项目A')

    with pytest.raises(ApiError) as exc:
        create_node(admin, root.id, 'category', '项目A')
    assert exc.value.status_code == 409

    other = create_node(admin, None, 'category', '另一个根')
    create_node(admin, other.id, 'category', '项目A')


def test_table_display_name_unique_globally(db_session, make_user):
    """资料表显示名全库唯一，文档允许重名。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '根')
    create_node(admin, root.id, 'table', '人员表')

    with pytest.raises(ApiError) as exc:
        create_node(admin, root.id, 'table', '人员表')
    assert exc.value.status_code == 409

    create_node(admin, root.id, 'document', '报告.docx')
    create_node(admin, root.id, 'document', '报告.docx')


def test_children_limit(db_session, make_user):
    """同一父节点下最多 200 个子节点。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '根')
    for index in range(MAX_CHILDREN):
        create_node(admin, root.id, 'document', f'文档{index}.txt')

    with pytest.raises(ApiError) as exc:
        create_node(admin, root.id, 'document', '溢出.txt')

    assert exc.value.status_code == 409


def test_move_updates_whole_subtree(db_session, make_user):
    """移动分类后，子树 path 与 depth 同步更新。"""
    admin = make_user('admin', role='admin')
    old_parent = create_node(admin, None, 'category', '旧根')
    new_parent = create_node(admin, None, 'category', '新根')
    moved = create_node(admin, old_parent.id, 'category', '移动分类')
    child = create_node(admin, moved.id, 'category', '子分类')

    move_node(admin, moved, new_parent.id)
    db_session.expire_all()

    assert moved.path == f'/{new_parent.id}/{moved.id}/'
    assert moved.depth == 2
    assert child.path == f'/{new_parent.id}/{moved.id}/{child.id}/'
    assert child.depth == 3


def test_move_into_own_subtree_is_rejected(db_session, make_user):
    """不能把节点移动到自身或后代节点下。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '根')
    child = create_node(admin, root.id, 'category', '子')

    with pytest.raises(ApiError) as exc:
        move_node(admin, root, child.id)

    assert exc.value.status_code == 400


def test_move_cannot_exceed_depth_limit(db_session, make_user):
    """移动后整棵子树最深节点不能超过 5 层。"""
    admin = make_user('admin', role='admin')
    parent = None
    for index in range(4):
        parent = create_node(admin, parent.id if parent else None, 'category', f'L{index}')
    deep_root = create_node(admin, None, 'category', '深根')
    deep_child = create_node(admin, deep_root.id, 'category', '深层')

    with pytest.raises(ApiError) as exc:
        move_node(admin, deep_root, parent.id)

    assert exc.value.status_code == 409


def test_soft_delete_marks_whole_subtree_with_one_batch(db_session, make_user):
    """删除分类时整棵子树使用同一个 delete_batch_id。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '根')
    child = create_node(admin, root.id, 'category', '子')
    document = create_node(admin, child.id, 'document', '报告.docx')

    batch_id, count = soft_delete_subtree(admin, root)
    db_session.expire_all()

    assert count == 3
    assert {root.delete_batch_id, child.delete_batch_id, document.delete_batch_id} == {batch_id}
    assert all(item.deleted_at is not None for item in (root, child, document))


def test_rename_checks_sibling_conflict(db_session, make_user):
    """重命名分类时校验同级重名。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '根')
    first = create_node(admin, root.id, 'category', 'A')
    create_node(admin, root.id, 'category', 'B')

    with pytest.raises(ApiError) as exc:
        rename_node(admin, first, 'B')

    assert exc.value.status_code == 409


def test_build_tree_hides_confidential_and_stubs_restricted(
    db_session, make_user
):
    """保密节点对无权限用户完全隐藏，普通无权限节点只暴露名称与类型。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    visible = create_node(admin, None, 'category', '公开分类')
    restricted = create_node(admin, None, 'category', '受限分类')
    create_node(admin, restricted.id, 'document', '内部文档.docx')
    create_node(admin, None, 'category', '保密分类', is_confidential=True)

    tree = build_tree(user)

    names = [item['name'] for item in tree]
    assert '公开分类' in names
    assert '受限分类' in names
    assert '保密分类' not in names
    restricted_item = next(item for item in tree if item['name'] == '受限分类')
    assert restricted_item['permission'] is None
    assert restricted_item['restricted'] is True
    assert restricted_item['children'] == []


def test_build_tree_includes_children_when_granted(db_session, make_user):
    """获得父分类 view 后，可以完整看到子树。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    root = create_node(admin, None, 'category', '项目')
    child = create_node(admin, root.id, 'category', '子项目')
    grant(db_session, root, user.id, 'view')

    tree = build_tree(user)
    root_item = next(item for item in tree if item['id'] == root.id)
    child_item = next(item for item in root_item['children'] if item['id'] == child.id)

    assert root_item['permission'] == 'view'
    assert child_item['permission'] == 'view'
    assert child_item['restricted'] is False
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_nodes.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.nodes'`。

- [ ] **Step 3: 实现节点服务**

`backend/services/nodes.py`：

```python
"""节点树领域服务：创建、重命名、移动、软删除与树裁剪。"""

import uuid
from datetime import datetime

from sqlalchemy import func, or_

from ..errors import ApiError
from ..extensions import db
from ..models.node import NODE_CATEGORY, NODE_DOCUMENT, NODE_TABLE, Node
from .acl import (
    effective_permission,
    effective_permission_map,
    is_hidden_by_confidential,
    permission_at_least,
)

MAX_DEPTH = 5
MAX_CHILDREN = 200


def _normalize_name(name):
    """校验并返回去掉首尾空白的节点名称。"""
    name = (name or '').strip()
    if not name:
        raise ApiError('名称不能为空')
    if len(name) > 255:
        raise ApiError('名称不能超过 255 个字符')
    return name


def _siblings(parent_id):
    """返回指定父节点下未删除的兄弟节点查询。"""
    query = Node.query.filter(Node.deleted_at.is_(None))
    if parent_id is None:
        return query.filter(Node.parent_id.is_(None))
    return query.filter(Node.parent_id == parent_id)


def _check_name_conflict(parent_id, node_type, name, exclude_id=None):
    """校验同级分类名与全库资料表名冲突。"""
    query = _siblings(parent_id)
    if exclude_id is not None:
        query = query.filter(Node.id != exclude_id)
    if node_type == NODE_CATEGORY:
        if query.filter(Node.node_type == NODE_CATEGORY, Node.name == name).first():
            raise ApiError('同级分类名称已存在', 409)
    elif node_type == NODE_TABLE:
        conflict = Node.query.filter(
            Node.node_type == NODE_TABLE,
            Node.name == name,
            Node.deleted_at.is_(None),
        )
        if exclude_id is not None:
            conflict = conflict.filter(Node.id != exclude_id)
        if conflict.first():
            raise ApiError('资料表显示名已存在', 409)


def _next_sort_order(parent_id):
    """返回指定父节点下新节点的排序号。"""
    current = _siblings(parent_id).with_entities(func.max(Node.sort_order)).scalar()
    return (current if current is not None else -1) + 1


def get_node(node_id, include_deleted=False):
    """
    按主键取节点。

    Args:
        node_id: 节点主键。
        include_deleted: 是否允许返回已软删除节点。

    Returns:
        Node: 节点对象。
    """
    node = db.session.get(Node, node_id)
    if node is None or (node.deleted_at is not None and not include_deleted):
        raise ApiError('节点不存在', 404)
    return node


def create_node(user, parent_id, node_type, name, is_confidential=False):
    """
    创建节点并维护物化路径。

    Args:
        user: 操作人。
        parent_id: 父节点 ID，根节点为 None。
        node_type: category/table/document。
        name: 显示名称。
        is_confidential: 是否保密。

    Returns:
        Node: 已写入并补齐 path 的节点。
    """
    if node_type not in (NODE_CATEGORY, NODE_TABLE, NODE_DOCUMENT):
        raise ApiError('节点类型不合法')
    name = _normalize_name(name)

    parent = None
    if parent_id is None:
        if user.role != 'admin':
            raise ApiError('只有管理员可以创建根分类', 403)
        depth = 1
    else:
        parent = get_node(parent_id)
        if parent.node_type != NODE_CATEGORY:
            raise ApiError('只有分类可以包含子节点')
        if not permission_at_least(effective_permission(user, parent), 'manage'):
            raise ApiError('没有在该分类下创建内容的权限', 403)
        db.session.execute(
            db.select(Node).filter(Node.id == parent.id).with_for_update()
        ).scalar_one()
        depth = parent.depth + 1

    if depth > MAX_DEPTH:
        raise ApiError(f'最多支持 {MAX_DEPTH} 层分类')
    if _siblings(parent_id).count() >= MAX_CHILDREN:
        raise ApiError(f'同一分类下最多 {MAX_CHILDREN} 个子节点', 409)
    _check_name_conflict(parent_id, node_type, name)

    node = Node(
        parent_id=parent_id,
        node_type=node_type,
        name=name,
        path='',
        depth=depth,
        sort_order=_next_sort_order(parent_id),
        is_confidential=is_confidential,
        created_by=user.id,
        updated_by=user.id,
    )
    db.session.add(node)
    db.session.flush()
    node.path = f"{parent.path if parent else '/'}{node.id}/"
    db.session.flush()
    return node


def rename_node(user, node, name):
    """
    重命名节点。

    Args:
        user: 操作人。
        node: 目标节点。
        name: 新名称。

    Returns:
        str: 旧名称，供审计记录。
    """
    if not permission_at_least(effective_permission(user, node), 'manage'):
        raise ApiError('没有重命名该节点的权限', 403)
    name = _normalize_name(name)
    _check_name_conflict(node.parent_id, node.node_type, name, exclude_id=node.id)
    old_name = node.name
    node.name = name
    node.updated_by = user.id
    db.session.flush()
    return old_name


def move_node(user, node, new_parent_id, new_sort_order=None):
    """
    移动节点并同步整棵子树的 path 与 depth。

    Args:
        user: 操作人。
        node: 目标节点。
        new_parent_id: 新父节点 ID，None 表示移到根层。
        new_sort_order: 可选的新排序号。

    Returns:
        Node: 移动后的节点。
    """
    if not permission_at_least(effective_permission(user, node), 'manage'):
        raise ApiError('没有移动该节点的权限', 403)

    new_parent = None
    if new_parent_id is not None:
        new_parent = get_node(new_parent_id)
        if new_parent.node_type != NODE_CATEGORY:
            raise ApiError('只能移动到分类下')
        if not permission_at_least(effective_permission(user, new_parent), 'manage'):
            raise ApiError('没有在目标分类下管理的权限', 403)
        if new_parent.path.startswith(node.path):
            raise ApiError('不能把节点移动到自身或子节点下')
    elif user.role != 'admin':
        raise ApiError('只有管理员可以移动到根目录', 403)

    subtree = Node.query.filter(
        or_(Node.id == node.id, Node.path.like(f'{node.path}%'))
    ).all()
    new_depth = 1 if new_parent is None else new_parent.depth + 1
    delta = new_depth - node.depth
    max_depth = max(item.depth for item in subtree)
    if max_depth + delta > MAX_DEPTH:
        raise ApiError(f'移动后超过 {MAX_DEPTH} 层限制', 409)

    if new_parent_id != node.parent_id:
        sibling_count = (
            _siblings(new_parent_id).filter(Node.id != node.id).count()
        )
        if sibling_count >= MAX_CHILDREN:
            raise ApiError(f'目标分类下最多 {MAX_CHILDREN} 个子节点', 409)
        _check_name_conflict(
            new_parent_id, node.node_type, node.name, exclude_id=node.id
        )

    old_path = node.path
    new_prefix = f"{new_parent.path if new_parent else '/'}{node.id}/"
    for item in subtree:
        item.path = new_prefix + item.path[len(old_path):]
        item.depth = item.depth + delta
        item.updated_by = user.id
    node.parent_id = new_parent_id
    node.sort_order = (
        _next_sort_order(new_parent_id)
        if new_sort_order is None
        else int(new_sort_order)
    )
    db.session.flush()
    return node


def soft_delete_subtree(user, node):
    """
    软删除节点及其整棵子树，使用同一批次号。

    Args:
        user: 操作人。
        node: 子树根节点。

    Returns:
        tuple[str, int]: 删除批次号与被删除节点数。
    """
    if not permission_at_least(effective_permission(user, node), 'manage'):
        raise ApiError('没有删除该节点的权限', 403)

    batch_id = uuid.uuid4().hex
    now = datetime.now()
    subtree = Node.query.filter(
        or_(Node.id == node.id, Node.path.like(f'{node.path}%'))
    ).all()
    for item in subtree:
        item.deleted_at = now
        item.delete_batch_id = batch_id
        item.updated_by = user.id
    db.session.flush()
    return batch_id, len(subtree)


def _payload(node, permission, restricted=False):
    """把节点序列化为前端结构。"""
    payload = {
        'id': node.id,
        'parent_id': node.parent_id,
        'node_type': node.node_type,
        'name': node.name,
        'depth': node.depth,
        'sort_order': node.sort_order,
        'is_confidential': node.is_confidential,
        'permission': permission,
        'restricted': restricted,
        'children': [],
    }
    if not restricted:
        payload['created_at'] = node.created_at.isoformat() if node.created_at else None
        payload['updated_at'] = node.updated_at.isoformat() if node.updated_at else None
    return payload


def build_tree(user, root_id=None):
    """
    按当前用户权限裁剪节点树。

    Args:
        user: 当前用户。
        root_id: 可选，只返回该节点子树。

    Returns:
        list[dict]: 嵌套树结构。
    """
    query = Node.query.filter(Node.deleted_at.is_(None))
    root = None
    if root_id is not None:
        root = get_node(root_id)
        query = query.filter(Node.path.like(f'{root.path}%'))
    nodes = query.order_by(
        Node.depth.asc(), Node.sort_order.asc(), Node.id.asc()
    ).all()
    permissions = effective_permission_map(user, nodes)

    by_parent = {}
    for item in nodes:
        by_parent.setdefault(item.parent_id, []).append(item)

    def build(item):
        """递归构建单个节点及其可见子节点。"""
        permission = permissions.get(item.id)
        if permission is None:
            if is_hidden_by_confidential(item):
                return None
            return _payload(item, None, restricted=True)
        children = []
        for child in by_parent.get(item.id, []):
            child_payload = build(child)
            if child_payload is not None:
                children.append(child_payload)
        payload = _payload(item, permission)
        payload['children'] = children
        return payload

    roots = [root] if root is not None else by_parent.get(None, [])
    result = [build(item) for item in roots]
    return [item for item in result if item is not None]
```

- [ ] **Step 4: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_nodes.py -v
```

预期：12 passed。

- [ ] **Step 5: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 7: 节点与授权 API

**Files:**
- Create: `backend/utils/permissions.py`
- Create: `backend/routes/nodes.py`
- Create: `tests/test_nodes_api.py`
- Modify: `backend/services/nodes.py`（导出 `serialize_node`）
- Modify: `backend/app.py`（注册 `nodes` 蓝图）

**Interfaces:**
- Produces: `require_node_permission(required, node_arg='node_id')` 装饰器
- Produces: `GET /api/nodes/tree`、`GET/POST /api/nodes`、`GET/PUT/DELETE /api/nodes/<id>`、`GET /api/nodes/<id>/children`
- Produces: `GET/POST/DELETE /api/nodes/<id>/acl`

- [ ] **Step 1: 写失败的 API 测试**

`tests/test_nodes_api.py`：

```python
"""节点树与节点 ACL 接口测试。"""

from backend.models.node import Node


def _create_category(client, headers, name, parent_id=None, confidential=False):
    """通过 API 创建分类并返回节点 JSON。"""
    response = client.post('/api/nodes', json={
        'parent_id': parent_id,
        'node_type': 'category',
        'name': name,
        'is_confidential': confidential,
    }, headers=headers)
    assert response.status_code == 201, response.get_json()
    return response.get_json()['node']


def test_admin_creates_category_tree(client, login, make_user):
    """管理员可以创建根分类与子分类，树接口返回嵌套结构。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    root = _create_category(client, headers, '重点人库')
    child = _create_category(client, headers, '研判报告', root['id'])

    response = client.get('/api/nodes/tree', headers=headers)

    assert response.status_code == 200
    tree = response.get_json()['tree']
    root_item = next(item for item in tree if item['id'] == root['id'])
    assert root_item['children'][0]['id'] == child['id']
    assert root_item['permission'] == 'manage'


def test_regular_user_cannot_create_in_other_category(
    client, login, make_user
):
    """无 manage 权限的普通用户不能在他人的分类下创建节点。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    root = _create_category(client, admin_headers, '项目')
    user_headers = login(user)

    response = client.post('/api/nodes', json={
        'parent_id': root['id'],
        'node_type': 'category',
        'name': '越权分类',
    }, headers=user_headers)

    assert response.status_code == 403


def test_restricted_and_confidential_nodes_in_tree(
    client, login, make_user, db_session
):
    """普通无权限节点是受限叶子，保密节点完全不出现。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    restricted = _create_category(client, admin_headers, '受限分类')
    _create_category(client, admin_headers, '公开文档', restricted['id'])
    confidential = _create_category(
        client, admin_headers, '保密分类', confidential=True
    )
    user_headers = login(user)

    tree = client.get('/api/nodes/tree', headers=user_headers).get_json()['tree']
    names = [item['name'] for item in tree]

    assert '受限分类' in names
    assert '保密分类' not in names
    restricted_item = next(item for item in tree if item['id'] == restricted['id'])
    assert restricted_item['restricted'] is True
    assert restricted_item['children'] == []

    detail = client.get(f"/api/nodes/{confidential['id']}", headers=user_headers)
    assert detail.status_code == 404


def test_acl_grant_enables_subtree_access(client, login, make_user, db_session):
    """管理员授权 view 后，用户可看到节点详情与子树。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    root = _create_category(client, admin_headers, '项目')
    child = _create_category(client, admin_headers, '子分类', root['id'])

    response = client.post(
        f"/api/nodes/{root['id']}/acl",
        json={
            'principal_type': 'user',
            'principal_id': user.id,
            'permission': 'view',
        },
        headers=admin_headers,
    )
    assert response.status_code == 201

    user_headers = login(user)
    detail = client.get(f"/api/nodes/{child['id']}", headers=user_headers)
    assert detail.status_code == 200
    assert detail.get_json()['node']['permission'] == 'view'


def test_manage_grant_allows_creating_child(client, login, make_user):
    """获得 manage 的用户可以在该分类下创建子分类。"""
    admin = make_user('admin', role='admin')
    user = make_user('manager')
    admin_headers = login(admin)
    root = _create_category(client, admin_headers, '项目')
    client.post(
        f"/api/nodes/{root['id']}/acl",
        json={
            'principal_type': 'user',
            'principal_id': user.id,
            'permission': 'manage',
        },
        headers=admin_headers,
    )

    user_headers = login(user)
    child = _create_category(client, user_headers, '子项目', root['id'])

    assert child['parent_id'] == root['id']


def test_acl_revoke_removes_access(client, login, make_user):
    """撤销授权后，用户重新变为无权限。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    root = _create_category(client, admin_headers, '项目')
    client.post(
        f"/api/nodes/{root['id']}/acl",
        json={'principal_type': 'user', 'principal_id': user.id, 'permission': 'view'},
        headers=admin_headers,
    )
    user_headers = login(user)
    assert client.get(f"/api/nodes/{root['id']}", headers=user_headers).status_code == 200

    response = client.delete(
        f"/api/nodes/{root['id']}/acl?principal_type=user&principal_id={user.id}",
        headers=admin_headers,
    )
    assert response.status_code == 200
    detail = client.get(f"/api/nodes/{root['id']}", headers=user_headers)
    assert detail.status_code == 200
    assert detail.get_json()['node']['restricted'] is True
    assert detail.get_json()['node']['permission'] is None


def test_move_endpoint_updates_path(client, login, make_user, db_session):
    """PUT 移动节点后，子树 path 同步更新并写审计。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    old_root = _create_category(client, headers, '旧根')
    new_root = _create_category(client, headers, '新根')
    moved = _create_category(client, headers, '移动节点', old_root['id'])

    response = client.put(
        f"/api/nodes/{moved['id']}",
        json={'parent_id': new_root['id']},
        headers=headers,
    )

    assert response.status_code == 200
    db_session.expire_all()
    node = db_session.get(Node, moved['id'])
    assert node.path == f"/{new_root['id']}/{moved['id']}/"
    assert node.depth == 2


def test_delete_endpoint_returns_batch_id(client, login, make_user, db_session):
    """删除分类返回批次号，子树全部进入回收站。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    root = _create_category(client, headers, '待删除')
    child = _create_category(client, headers, '子节点', root['id'])

    response = client.delete(f"/api/nodes/{root['id']}", headers=headers)

    assert response.status_code == 200
    payload = response.get_json()
    assert payload['deleted_count'] == 2
    db_session.expire_all()
    assert db_session.get(Node, child['id']).delete_batch_id == payload['batch_id']
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_nodes_api.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.routes.nodes'`。

- [ ] **Step 3: 导出节点序列化函数**

在 `backend/services/nodes.py` 末尾增加：

```python
def serialize_node(node, permission, restricted=False):
    """
    对外暴露的节点序列化函数。

    Args:
        node: Node 对象。
        permission: 当前用户对该节点的有效权限。
        restricted: 是否只暴露名称与类型。

    Returns:
        dict: 前端可用的节点结构。
    """
    return _payload(node, permission, restricted)
```

- [ ] **Step 4: 实现权限装饰器**

`backend/utils/permissions.py`：

```python
"""节点级权限装饰器。"""

from functools import wraps

from flask import g
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models.node import Node
from ..services.acl import effective_permission, permission_at_least
from .auth import get_current_user


def require_node_permission(required, node_arg='node_id'):
    """
    要求当前用户对路由参数中的节点至少具备指定权限。

    Args:
        required: view/edit/manage。
        node_arg: 路由参数名，默认 node_id。

    Returns:
        function: 装饰器。
    """

    def decorator(func):
        @wraps(func)
        @jwt_required()
        def wrapper(*args, **kwargs):
            user = get_current_user()
            node = db.session.get(Node, int(kwargs[node_arg]))
            if node is None or node.deleted_at is not None:
                raise ApiError('节点不存在', 404)
            permission = effective_permission(user, node)
            if permission is None:
                if node.is_confidential:
                    raise ApiError('节点不存在', 404)
                raise ApiError('没有访问该节点的权限', 403)
            if not permission_at_least(permission, required):
                raise ApiError('没有执行该操作的权限', 403)
            g.current_node = node
            g.current_permission = permission
            return func(*args, **kwargs)

        return wrapper

    return decorator
```

- [ ] **Step 5: 实现节点路由**

`backend/routes/nodes.py`：

```python
"""节点树与节点 ACL 接口。"""

from flask import Blueprint, g, jsonify, request
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models.acl import NodeAcl
from ..models.node import NODE_CATEGORY, Node
from ..models.user import User
from ..models.user_group import UserGroup
from ..services.acl import (
    PERMISSION_LEVELS,
    effective_permission,
    effective_permission_map,
    is_hidden_by_confidential,
    permission_at_least,
)
from ..services.audit import record_audit
from ..services.nodes import (
    build_tree,
    create_node,
    get_node,
    move_node,
    rename_node,
    serialize_node,
    soft_delete_subtree,
)
from ..utils.auth import get_current_user
from ..utils.permissions import require_node_permission

bp = Blueprint('nodes', __name__, url_prefix='/api/nodes')


@bp.route('/tree', methods=['GET'], strict_slashes=False)
@jwt_required()
def tree():
    """返回当前用户可见的节点树。"""
    user = get_current_user()
    return jsonify({'tree': build_tree(user)}), 200


@bp.route('/<int:node_id>', methods=['GET'], strict_slashes=False)
@jwt_required()
def node_detail(node_id):
    """返回节点详情与当前用户有效权限。"""
    user = get_current_user()
    node = get_node(node_id)
    permission = effective_permission(user, node)
    if permission is None:
        if is_hidden_by_confidential(node):
            raise ApiError('节点不存在', 404)
        return jsonify({'node': serialize_node(node, None, restricted=True)}), 200
    return jsonify({'node': serialize_node(node, permission)}), 200


@bp.route('', methods=['POST'], strict_slashes=False)
@jwt_required()
def create_node_endpoint():
    """新建分类节点；资料表与文档由后续模块创建。"""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    node_type = data.get('node_type', NODE_CATEGORY)
    if node_type != NODE_CATEGORY:
        raise ApiError('资料表与文档创建将在后续模块提供')

    node = create_node(
        user,
        data.get('parent_id'),
        node_type,
        data.get('name'),
        bool(data.get('is_confidential', False)),
    )
    record_audit(
        'node.create',
        target_type='node',
        target_id=node.id,
        target_name=node.name,
        detail={'parent_id': node.parent_id, 'node_type': node.node_type},
        user=user,
    )
    db.session.commit()
    return jsonify({'node': serialize_node(node, 'manage')}), 201


@bp.route('/<int:node_id>', methods=['PUT'], strict_slashes=False)
@require_node_permission('manage')
def update_node_endpoint(node_id):
    """重命名、移动、排序或切换保密标记。"""
    user = get_current_user()
    node = g.current_node
    data = request.get_json(silent=True) or {}
    changed = []

    if 'name' in data and data['name'] != node.name:
        old_name = rename_node(user, node, data['name'])
        changed.append({'field': 'name', 'old': old_name, 'new': node.name})
    if 'is_confidential' in data:
        value = bool(data['is_confidential'])
        if value != node.is_confidential:
            changed.append({
                'field': 'is_confidential',
                'old': node.is_confidential,
                'new': value,
            })
            node.is_confidential = value
            node.updated_by = user.id
    if 'parent_id' in data and data['parent_id'] != node.parent_id:
        move_node(user, node, data['parent_id'], data.get('sort_order'))
        changed.append({
            'field': 'parent_id',
            'new': data['parent_id'],
        })
    elif 'sort_order' in data:
        node.sort_order = int(data['sort_order'])
        node.updated_by = user.id
        changed.append({'field': 'sort_order', 'new': node.sort_order})

    if not changed:
        raise ApiError('没有可更新的字段')
    record_audit(
        'node.update',
        target_type='node',
        target_id=node.id,
        target_name=node.name,
        detail={'changed': changed},
        user=user,
    )
    db.session.commit()
    return jsonify({'node': serialize_node(node, g.current_permission)}), 200


@bp.route('/<int:node_id>', methods=['DELETE'], strict_slashes=False)
@require_node_permission('manage')
def delete_node_endpoint(node_id):
    """软删除节点及其整棵子树。"""
    user = get_current_user()
    node = g.current_node
    batch_id, deleted_count = soft_delete_subtree(user, node)
    record_audit(
        'node.delete',
        target_type='node',
        target_id=node.id,
        target_name=node.name,
        detail={'batch_id': batch_id, 'deleted_count': deleted_count},
        user=user,
    )
    db.session.commit()
    return jsonify({'batch_id': batch_id, 'deleted_count': deleted_count}), 200


@bp.route('/<int:node_id>/children', methods=['GET'], strict_slashes=False)
@require_node_permission('view')
def node_children(node_id):
    """返回直接子节点，按权限裁剪。"""
    user = get_current_user()
    children = (
        Node.query.filter(
            Node.parent_id == node_id,
            Node.deleted_at.is_(None),
        )
        .order_by(Node.sort_order.asc(), Node.id.asc())
        .all()
    )
    permissions = effective_permission_map(user, children)
    items = []
    for child in children:
        permission = permissions.get(child.id)
        if permission is None:
            if is_hidden_by_confidential(child):
                continue
            items.append(serialize_node(child, None, restricted=True))
        else:
            items.append(serialize_node(child, permission))
    return jsonify({'children': items}), 200


@bp.route('/<int:node_id>/acl', methods=['GET'], strict_slashes=False)
@require_node_permission('manage')
def list_acl(node_id):
    """查看节点上的直接授权。"""
    rows = NodeAcl.query.filter_by(node_id=node_id).order_by(NodeAcl.id.asc()).all()
    items = []
    for row in rows:
        if row.principal_type == 'user':
            principal = db.session.get(User, row.principal_id)
            name = principal.username if principal else None
        else:
            principal = db.session.get(UserGroup, row.principal_id)
            name = principal.name if principal else None
        items.append({
            'id': row.id,
            'principal_type': row.principal_type,
            'principal_id': row.principal_id,
            'principal_name': name,
            'permission': row.permission,
            'granted_by': row.granted_by,
        })
    return jsonify({'acl': items}), 200


@bp.route('/<int:node_id>/acl', methods=['POST'], strict_slashes=False)
@require_node_permission('manage')
def grant_acl(node_id):
    """新增或更新一条授权。"""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    principal_type = data.get('principal_type')
    principal_id = data.get('principal_id')
    permission = data.get('permission')

    if principal_type not in ('user', 'group'):
        raise ApiError('授权对象类型不合法')
    if permission not in PERMISSION_LEVELS:
        raise ApiError('权限档位不合法')
    if not permission_at_least(g.current_permission, permission):
        raise ApiError('不能授出高于自己的权限', 403)
    if principal_type == 'user':
        principal = db.session.get(User, int(principal_id))
        if principal is None:
            raise ApiError('用户不存在', 404)
    else:
        principal = db.session.get(UserGroup, int(principal_id))
        if principal is None:
            raise ApiError('用户组不存在', 404)

    row = NodeAcl.query.filter_by(
        node_id=node_id,
        principal_type=principal_type,
        principal_id=int(principal_id),
    ).first()
    if row is None:
        row = NodeAcl(
            node_id=node_id,
            principal_type=principal_type,
            principal_id=int(principal_id),
            permission=permission,
            granted_by=user.id,
        )
        db.session.add(row)
    else:
        row.permission = permission
        row.granted_by = user.id
    record_audit(
        'node.acl.grant',
        target_type='node',
        target_id=node_id,
        target_name=g.current_node.name,
        detail={
            'principal_type': principal_type,
            'principal_id': int(principal_id),
            'permission': permission,
        },
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '授权成功'}), 201


@bp.route('/<int:node_id>/acl', methods=['DELETE'], strict_slashes=False)
@require_node_permission('manage')
def revoke_acl(node_id):
    """撤销指定主体的直接授权。"""
    user = get_current_user()
    principal_type = request.args.get('principal_type')
    principal_id = request.args.get('principal_id')
    if principal_type not in ('user', 'group') or not principal_id:
        raise ApiError('缺少 principal_type 或 principal_id')

    row = NodeAcl.query.filter_by(
        node_id=node_id,
        principal_type=principal_type,
        principal_id=int(principal_id),
    ).first()
    if row is None:
        raise ApiError('授权记录不存在', 404)
    db.session.delete(row)
    record_audit(
        'node.acl.revoke',
        target_type='node',
        target_id=node_id,
        target_name=g.current_node.name,
        detail={'principal_type': principal_type, 'principal_id': int(principal_id)},
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '授权已撤销'}), 200
```

在 `backend/app.py` 中注册：

```python
from .routes.nodes import bp as nodes_bp

app.register_blueprint(nodes_bp)
```

- [ ] **Step 6: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_nodes_api.py -v
```

预期：8 passed。

- [ ] **Step 7: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 8: 回收站服务与接口

**Files:**
- Create: `backend/services/recycle_bin.py`
- Create: `backend/routes/recycle_bin.py`
- Create: `tests/test_recycle_bin.py`
- Modify: `backend/app.py`（注册 `recycle_bin` 蓝图）

**Interfaces:**
- Produces: `list_recycle_batches(user, page=1, page_size=20) -> tuple[list[dict], int]`
- Produces: `restore_batch(user, batch_id) -> int`
- Produces: `purge_batch(user, batch_id, confirm_name) -> int`
- Produces: `purge_expired(days=30) -> int`
- Produces: `register_purge_handler(node_type, handler)`
- Produces: `GET /api/recycle-bin`、`POST /api/recycle-bin/<batch_id>/restore`、`DELETE /api/recycle-bin/<batch_id>`

- [ ] **Step 1: 写失败的回收站测试**

`tests/test_recycle_bin.py`：

```python
"""回收站批次列表、恢复与彻底删除测试。"""

from datetime import datetime

import pytest

from backend.errors import ApiError
from backend.models.node import Node
from backend.services.nodes import create_node, soft_delete_subtree
from backend.services.recycle_bin import (
    list_recycle_batches,
    purge_batch,
    restore_batch,
)


def _deleted_tree(db_session, admin):
    """构造一棵已删除的三层分类树。"""
    root = create_node(admin, None, 'category', '待删除根')
    child = create_node(admin, root.id, 'category', '子分类')
    document = create_node(admin, child.id, 'document', '报告.docx')
    batch_id, count = soft_delete_subtree(admin, root)
    db_session.commit()
    return root, child, document, batch_id, count


def test_list_batches_groups_deleted_nodes(db_session, make_user):
    """回收站按 delete_batch_id 聚合并返回条目数。"""
    admin = make_user('admin', role='admin')
    root, _, _, batch_id, count = _deleted_tree(db_session, admin)

    batches, total = list_recycle_batches(admin)

    assert total == 1
    assert batches[0]['batch_id'] == batch_id
    assert batches[0]['node_count'] == count
    assert batches[0]['root_name'] == root.name


def test_restore_batch_brings_back_whole_subtree(db_session, make_user):
    """整批恢复后节点回到原父链。"""
    admin = make_user('admin', role='admin')
    root, child, document, batch_id, _ = _deleted_tree(db_session, admin)

    restored = restore_batch(admin, batch_id)
    db_session.expire_all()

    assert restored == 3
    for node in (root, child, document):
        fresh = db_session.get(Node, node.id)
        assert fresh.deleted_at is None
        assert fresh.delete_batch_id is None


def test_restore_rejects_when_parent_missing(db_session, make_user):
    """父节点已被彻底删除时，恢复返回 409。"""
    admin = make_user('admin', role='admin')
    parent = create_node(admin, None, 'category', '父分类')
    child = create_node(admin, parent.id, 'category', '子分类')
    batch_id, _ = soft_delete_subtree(admin, child)
    parent.deleted_at = datetime.now()
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        restore_batch(admin, batch_id)

    assert exc.value.status_code == 409


def test_purge_requires_matching_confirm_name(db_session, make_user):
    """彻底删除必须输入正确的根节点名称。"""
    admin = make_user('admin', role='admin')
    root, _, _, batch_id, _ = _deleted_tree(db_session, admin)

    with pytest.raises(ApiError) as exc:
        purge_batch(admin, batch_id, '错误名称')

    assert exc.value.status_code == 400
    assert '名称' in exc.value.message


def test_purge_removes_nodes_and_acl(db_session, make_user):
    """确认名称后物理删除整批节点。"""
    from tests.helpers import grant

    admin = make_user('admin', role='admin')
    root, child, document, batch_id, _ = _deleted_tree(db_session, admin)
    grant(db_session, root, admin.id, 'manage')
    db_session.commit()

    removed = purge_batch(admin, batch_id, root.name)
    db_session.commit()

    assert removed == 3
    assert db_session.get(Node, root.id) is None
    assert db_session.get(Node, child.id) is None
    assert db_session.get(Node, document.id) is None


def test_recycle_bin_api_flow(client, login, make_user):
    """接口层完成列表、恢复、再删除的闭环。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    root = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': '待删除',
    }, headers=headers).get_json()['node']
    deleted = client.delete(f"/api/nodes/{root['id']}", headers=headers).get_json()

    listing = client.get('/api/recycle-bin', headers=headers)
    assert listing.status_code == 200
    assert listing.get_json()['total'] == 1
    assert listing.get_json()['batches'][0]['batch_id'] == deleted['batch_id']

    restore = client.post(
        f"/api/recycle-bin/{deleted['batch_id']}/restore",
        headers=headers,
    )
    assert restore.status_code == 200
    assert restore.get_json()['restored_count'] == 1

    deleted_again = client.delete(
        f"/api/nodes/{root['id']}", headers=headers
    ).get_json()
    purge = client.delete(
        f"/api/recycle-bin/{deleted_again['batch_id']}",
        json={'confirm_name': '待删除'},
        headers=headers,
    )
    assert purge.status_code == 200
    assert purge.get_json()['purged_count'] == 1
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_recycle_bin.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.recycle_bin'`。

- [ ] **Step 3: 实现回收站服务**

`backend/services/recycle_bin.py`：

```python
"""回收站：软删除批次查询、恢复与彻底删除。"""

from datetime import datetime, timedelta

from ..errors import ApiError
from ..extensions import db
from ..models.acl import NodeAcl
from ..models.node import Node
from .acl import effective_permission, permission_at_least

PURGE_HANDLERS = {}


def register_purge_handler(node_type, handler):
    """
    注册某类节点的物理清理逻辑。

    Args:
        node_type: category/table/document。
        handler: 接收 Node 列表的可调用对象。
    """
    PURGE_HANDLERS[node_type] = handler


def _category_purge_handler(nodes):
    """分类没有额外物理资源需要清理。"""
    return None


register_purge_handler('category', _category_purge_handler)


def _batch_nodes(batch_id):
    """读取一个删除批次内的全部节点，按层级升序。"""
    nodes = (
        Node.query.filter_by(delete_batch_id=batch_id)
        .order_by(Node.depth.asc(), Node.id.asc())
        .all()
    )
    if not nodes:
        raise ApiError('回收站条目不存在', 404)
    return nodes


def _roots(nodes):
    """返回批次内父节点不在本批次的根节点。"""
    ids = {node.id for node in nodes}
    return [node for node in nodes if node.parent_id not in ids]


def _require_batch_manage(user, nodes):
    """校验用户对批次根节点具备 manage 权限。"""
    if user.role == 'admin':
        return
    for root in _roots(nodes):
        permission = effective_permission(user, root, include_deleted=True)
        if permission_at_least(permission, 'manage'):
            return
    raise ApiError('没有权限操作该回收站条目', 403)


def list_recycle_batches(user, page=1, page_size=20):
    """
    分页列出当前用户可管理的回收站批次。

    Args:
        user: 当前用户。
        page: 页码。
        page_size: 每页条数。

    Returns:
        tuple[list[dict], int]: 批次列表与总数。
    """
    page = max(int(page or 1), 1)
    page_size = min(max(int(page_size or 20), 1), 100)
    rows = (
        db.session.query(
            Node.delete_batch_id,
            db.func.max(Node.deleted_at),
            db.func.count(Node.id),
        )
        .filter(Node.delete_batch_id.isnot(None))
        .group_by(Node.delete_batch_id)
        .order_by(db.func.max(Node.deleted_at).desc())
        .all()
    )

    visible = []
    for batch_id, deleted_at, node_count in rows:
        nodes = (
            Node.query.filter_by(delete_batch_id=batch_id)
            .order_by(Node.depth.asc(), Node.id.asc())
            .all()
        )
        if not nodes:
            continue
        root = nodes[0]
        if user.role != 'admin':
            permission = effective_permission(user, root, include_deleted=True)
            if not permission_at_least(permission, 'manage'):
                continue
        visible.append({
            'batch_id': batch_id,
            'root_id': root.id,
            'root_name': root.name,
            'root_type': root.node_type,
            'node_count': node_count,
            'deleted_at': deleted_at.isoformat() if deleted_at else None,
            'can_restore': True,
        })

    total = len(visible)
    start = (page - 1) * page_size
    return visible[start:start + page_size], total


def _check_restore_conflicts(nodes):
    """恢复前校验父节点与同级名称冲突。"""
    roots = _roots(nodes)
    for root in roots:
        if root.parent_id is not None:
            parent = db.session.get(Node, root.parent_id)
            if parent is None or parent.deleted_at is not None:
                raise ApiError('父节点不存在或已删除，无法恢复', 409)
        if root.node_type == 'category':
            conflict = Node.query.filter(
                Node.parent_id == root.parent_id,
                Node.node_type == 'category',
                Node.name == root.name,
                Node.deleted_at.is_(None),
            ).first()
            if conflict:
                raise ApiError(f'同级已存在同名分类：{root.name}', 409)
        elif root.node_type == 'table':
            conflict = Node.query.filter(
                Node.node_type == 'table',
                Node.name == root.name,
                Node.deleted_at.is_(None),
            ).first()
            if conflict:
                raise ApiError(f'资料表显示名已存在：{root.name}', 409)


def restore_batch(user, batch_id):
    """
    按批次整棵恢复节点。

    Args:
        user: 操作人。
        batch_id: 删除批次号。

    Returns:
        int: 恢复的节点数。
    """
    nodes = _batch_nodes(batch_id)
    _require_batch_manage(user, nodes)
    _check_restore_conflicts(nodes)
    for node in nodes:
        node.deleted_at = None
        node.delete_batch_id = None
        node.updated_by = user.id
    db.session.flush()
    return len(nodes)


def _purge_batch_unchecked(batch_id):
    """不校验权限地物理删除一个批次，供定时清理复用。"""
    nodes = _batch_nodes(batch_id)
    handlers = {}
    for node in nodes:
        handlers.setdefault(node.node_type, []).append(node)
    for node_type, items in handlers.items():
        handler = PURGE_HANDLERS.get(node_type)
        if handler is None:
            raise ApiError(
                f'{node_type} 类型的物理清理尚未启用，请先完成对应模块',
                409,
            )
        handler(items)

    ids = [node.id for node in nodes]
    NodeAcl.query.filter(NodeAcl.node_id.in_(ids)).delete(synchronize_session=False)
    for node in sorted(nodes, key=lambda item: item.depth, reverse=True):
        db.session.delete(node)
    db.session.flush()
    return len(nodes)


def purge_batch(user, batch_id, confirm_name):
    """
    彻底删除一个回收站批次。

    Args:
        user: 操作人。
        batch_id: 删除批次号。
        confirm_name: 用户输入的根节点名称。

    Returns:
        int: 物理删除的节点数。
    """
    nodes = _batch_nodes(batch_id)
    _require_batch_manage(user, nodes)
    root = nodes[0]
    if (confirm_name or '').strip() != root.name:
        raise ApiError('输入的条目名称不匹配，无法彻底删除')
    return _purge_batch_unchecked(batch_id)


def purge_expired(days=30):
    """
    清理超过保留期的回收站批次。

    Args:
        days: 保留天数。

    Returns:
        int: 物理删除的节点总数。
    """
    cutoff = datetime.now() - timedelta(days=days)
    batch_ids = [
        row[0]
        for row in db.session.query(Node.delete_batch_id)
        .filter(Node.deleted_at < cutoff, Node.delete_batch_id.isnot(None))
        .distinct()
        .all()
    ]
    removed = 0
    for batch_id in batch_ids:
        removed += _purge_batch_unchecked(batch_id)
    return removed
```

- [ ] **Step 4: 实现回收站接口**

`backend/routes/recycle_bin.py`：

```python
"""回收站接口。"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..services.audit import record_audit
from ..services.recycle_bin import list_recycle_batches, purge_batch, restore_batch
from ..utils.auth import get_current_user

bp = Blueprint('recycle_bin', __name__, url_prefix='/api/recycle-bin')


@bp.route('', methods=['GET'], strict_slashes=False)
@jwt_required()
def list_batches():
    """列出当前用户权限范围内的回收站批次。"""
    user = get_current_user()
    batches, total = list_recycle_batches(
        user,
        page=request.args.get('page', 1),
        page_size=request.args.get('page_size', 20),
    )
    return jsonify({'total': total, 'batches': batches}), 200


@bp.route('/<batch_id>/restore', methods=['POST'], strict_slashes=False)
@jwt_required()
def restore(batch_id):
    """整批恢复节点。"""
    user = get_current_user()
    restored_count = restore_batch(user, batch_id)
    record_audit(
        'recycle.restore',
        target_type='batch',
        target_name=batch_id,
        detail={'restored_count': restored_count},
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '恢复成功', 'restored_count': restored_count}), 200


@bp.route('/<batch_id>', methods=['DELETE'], strict_slashes=False)
@jwt_required()
def purge(batch_id):
    """输入根节点名称后彻底删除。"""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    purged_count = purge_batch(user, batch_id, data.get('confirm_name', ''))
    record_audit(
        'recycle.purge',
        target_type='batch',
        target_name=batch_id,
        detail={'purged_count': purged_count},
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '已彻底删除', 'purged_count': purged_count}), 200
```

在 `backend/app.py` 中注册：

```python
from .routes.recycle_bin import bp as recycle_bin_bp

app.register_blueprint(recycle_bin_bp)
```

- [ ] **Step 5: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_recycle_bin.py -v
```

预期：6 passed。

- [ ] **Step 6: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 9: 初始化脚本、环境与全量回归

**Files:**
- Create: `backend/scripts/__init__.py`
- Create: `backend/scripts/init_db.py`
- Modify: `.env.example`
- Modify: `README.md`
- Modify: `requirements.txt`（已含 pytest）

**Interfaces:**
- Produces: `.venv\Scripts\python.exe -m backend.scripts.init_db [--reset] [--yes]`
- Produces: 默认管理员账号由 `ADMIN_INIT_PASSWORD` 决定，首次登录强制改密

- [ ] **Step 1: 写初始化脚本**

`backend/scripts/__init__.py` 为空文件。

`backend/scripts/init_db.py`：

```python
"""建库、建表与初始管理员脚本。"""

import argparse
import os
import sys

import pymysql

from backend.app import create_app
from backend.config import DATASHARE_DB_CONFIG, DB_CONFIG
from backend.extensions import db
from backend.models.user import User
from backend.utils.auth import hash_password


def ensure_database(config, reset=False):
    """
    创建或重建单个数据库。

    Args:
        config: 数据库配置字典。
        reset: 为 True 时先 DROP 再创建。
    """
    connection = pymysql.connect(
        host=config['host'],
        port=config['port'],
        user=config['user'],
        password=config['password'],
        charset='utf8mb4',
        autocommit=True,
    )
    try:
        with connection.cursor() as cursor:
            if reset:
                cursor.execute(f"DROP DATABASE IF EXISTS `{config['database']}`")
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{config['database']}` "
                "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
            )
    finally:
        connection.close()


def ensure_admin():
    """确保存在一个可登录的管理员账号。"""
    admin = User.query.filter_by(role='admin').first()
    if admin:
        return admin
    password = os.getenv('ADMIN_INIT_PASSWORD', 'Admin123456')
    admin = User(
        username=os.getenv('ADMIN_INIT_USERNAME', 'admin'),
        password_hash=hash_password(password),
        role='admin',
        status='active',
        must_change_password=True,
    )
    db.session.add(admin)
    db.session.commit()
    print(f'已创建管理员：{admin.username} / {password}（首次登录请改密）')
    return admin


def main():
    """解析参数并执行建库建表。"""
    parser = argparse.ArgumentParser(description='初始化 DS-System 数据库')
    parser.add_argument('--reset', action='store_true', help='删除并重建两个数据库')
    parser.add_argument('--yes', action='store_true', help='跳过 reset 确认')
    args = parser.parse_args()

    if args.reset and not args.yes:
        answer = input('将删除 ds_system 与 ds_data，输入 YES 继续：')
        if answer != 'YES':
            print('已取消')
            return 1

    ensure_database(DB_CONFIG, reset=args.reset)
    ensure_database(DATASHARE_DB_CONFIG, reset=args.reset)

    app = create_app()
    with app.app_context():
        db.create_all()
        ensure_admin()
    print('数据库初始化完成')
    return 0


if __name__ == '__main__':
    sys.exit(main())
```

- [ ] **Step 2: 更新环境示例与说明**

`.env.example` 至少包含：

```text
DB_USER=root
DB_PASSWORD=root
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=ds_system
DATASHARE_DB_NAME=ds_data
DATASHARE_DB_BIND=data
ADMIN_INIT_USERNAME=admin
ADMIN_INIT_PASSWORD=Admin123456
```

`README.md` 新增“第一阶段数据库初始化”小节：

````markdown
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
````

- [ ] **Step 3: 本地验证初始化脚本（不动真实业务库）**

先只确认脚本可导入、参数可解析：

```powershell
.venv\Scripts\python.exe -m backend.scripts.init_db --help
```

预期：打印 `--reset` 与 `--yes` 帮助信息，不连接数据库。

- [ ] **Step 4: 全量回归**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。记录通过数量。

- [ ] **Step 5: 静态检查**

```powershell
.venv\Scripts\python.exe -m compileall backend tests
```

预期：无语法错误。

- [ ] **Step 6: 检查点**

用 `git status --short` 确认只新增/修改计划内文件；不提交，等待用户确认。

---

## 自查：规格覆盖与阶段边界

### 已覆盖的规格条目

| 规格条目 | 对应任务 |
| --- | --- |
| 2.4 数据库命名 `ds_system` / `ds_data` | Task 1、Task 2、Task 9 |
| 3.1 统一树、5 层、200 子节点、分类重名、表名唯一、文档可重名 | Task 6 |
| 3.1 移动后同步子树 `path`/`depth` | Task 6、Task 7 |
| 4.1 全局角色 admin/user | Task 2、Task 5 |
| 4.2 三档权限、只增不减继承、组并集、授出不得越权 | Task 5、Task 7 |
| 4.3 保密节点不可见 | Task 6、Task 7 |
| 5.3 系统列与物理表 | 第二阶段计划 |
| 8.1 注册待审核、停用、密码规则、强制改密 | Task 4 |
| 8.2 审计写操作 | Task 3、Task 7、Task 8 |
| 9.1 分类整棵子树软删除 | Task 6、Task 8 |
| 9.2 30 天保留、整批恢复、彻底删除二次确认 | Task 8（定时任务入口 `purge_expired`，调度在第六阶段接入） |
| 12.1 users/nodes/node_acl/audit_logs/user_groups | Task 2 |
| 13.2 节点树与 ACL 接口 | Task 7 |
| 13.5 审计与回收站接口 | Task 3、Task 8 |
| 15 错误码 400/401/403/404/409 | Task 1、Task 7、Task 8 |
| 16.1 后端单元/接口测试、独立测试库 | Task 1 至 Task 8 |

### 明确留给后续计划

| 内容 | 计划 |
| --- | --- |
| 资料表元数据、字段设计器、物理表 DDL、行 CRUD、导入导出、附件 | 第二阶段 |
| 文档实体、版本、预览、正文抽取、全文检索 | 第三阶段 |
| 用户组管理界面、访问申请、通知中心、授权面板 | 第四阶段 |
| 前端主框架、分类树 UI、表/文档页面 | 第五阶段 |
| 备份、Windows 服务、定时清理调度 | 第六阶段 |

### 本计划采用的实现口径（需评审确认）

1. **保密继承**：任一祖先为保密节点时，无 `view` 权限用户看不到该祖先及其整棵子树；实现上不单独放行“仅授权了孙节点”的用户。
2. **受限节点**：非保密但无权限的节点在树中作为“受限叶子”返回，只含 `id`、`parent_id`、`node_type`、`name`、`restricted=true`，不返回子节点，避免名称泄露扩大。
3. **根分类创建**：仅 `admin` 可创建根分类；普通用户只能在拥有 `manage` 的分类下创建子分类。规格未明确根层归属，这是最小权限选择。
4. **回收站可见性**：按删除批次根节点的有效 `manage` 权限判断（含父链继承与根节点直接授权），管理员可见全部。
5. **表/文档节点创建**：第一阶段 API 只允许 `category`，`table`/`document` 的创建随第二、第三阶段接入，避免产生没有元数据的半成品节点。
6. **测试隔离**：测试库使用 `ds_system_test` / `ds_data_test`；每个用例在独立连接事务中执行，结束后回滚，满足规格 16.1 的事务隔离要求。

### 类型与命名一致性检查

- 权限字符串统一为 `view`/`edit`/`manage`，没有 `export` 档位；导出权限按规格归入 `view` 并单独记审计。
- 节点类型统一为 `category`/`table`/`document`。
- 批次号统一使用 `delete_batch_id`（模型）与 `batch_id`（接口），长度 32 位十六进制。
- 当前用户统一通过 `get_current_user()` 获取，不在路由内重复解析 JWT。
- 所有权限判断统一走 `backend/services/acl.py`，不在路由内手写继承逻辑。
