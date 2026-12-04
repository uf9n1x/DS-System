"""pytest 公共夹具：独立测试库、事务回滚、用户与登录。"""

import os
import shutil
import tempfile

import pymysql
import pytest
from sqlalchemy.orm import scoped_session, sessionmaker

from backend.app import create_app
from backend.config import DATASHARE_DB_BIND, DB_CONFIG
from backend.extensions import db
from backend.models.user import User
from backend.utils.auth import hash_password
from backend.utils.db import build_mysql_uri

TEST_SYSTEM_DB = os.getenv('TEST_DB_NAME', 'ds_system_test')
TEST_DATA_DB = os.getenv('TEST_DATA_DB_NAME', 'ds_data_test')
TEST_PASSWORD = 'TestPass123'
BUSINESS_DATABASES = frozenset({'ds_system', 'ds_data'})


def _assert_safe_test_databases():
    """
    环境层兜底：测试进程绝不能指向业务库。

    阶段十二 Task2 曾因护栏测试在红灯阶段直接执行 `DROP DATABASE`，
    把业务库清空（已恢复）。此断言在收集阶段就把“测试进程连业务库”
    变成硬失败，与脚本层库名守卫构成双层防护。

    Raises:
        RuntimeError: 测试库名指向业务库时。
    """
    # 只校验测试库名：pytest 仍会从 .env 读到业务库的连接凭据（host/user），
    # 但所有 fixture 都会把 database 覆写成 TEST_*，因此校验目标就是这两个值。
    configured = {
        'TEST_DB_NAME': TEST_SYSTEM_DB,
        'TEST_DATA_DB_NAME': TEST_DATA_DB,
    }
    for key, name in configured.items():
        if (name or '').strip().lower() in BUSINESS_DATABASES:
            raise RuntimeError(
                f'pytest 拒绝启动：{key}={name} 是业务库。'
                '测试库必须使用 ds_system_test / ds_data_test。'
            )
        if not (name or '').strip().lower().endswith(('_test', '_e2e', '_probe')):
            raise RuntimeError(
                f'pytest 拒绝启动：{key}={name} 不是一次性测试库'
                '（只允许以 _test / _e2e / _probe 结尾）。'
            )


_assert_safe_test_databases()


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
                    "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
    finally:
        connection.close()


def _redirect_default_folders(uploads, backups):
    """
    把模块级默认目录指向临时目录，返回还原三元组列表。

    Args:
        uploads: 临时上传目录。
        backups: 临时备份目录。

    Returns:
        list[tuple]: (模块, 属性名, 原值)。
    """
    from backend.utils import paths as paths_module

    restores = []
    targets = [
        (paths_module, 'DEFAULT_UPLOAD_FOLDER', uploads),
        (paths_module, 'DEFAULT_BACKUP_FOLDER', backups),
    ]
    for module, name, value in targets:
        restores.append((module, name, getattr(module, name)))
        setattr(module, name, value)
    return restores


@pytest.fixture(scope='session')
def app(prepare_databases):
    """创建测试应用，并重建全部系统表。

    上传目录与备份目录指向会话级临时目录：否则每个用例的上传/备份产物都会
    落进真实 `backend/uploads` 与 `backups/`，长期累积成上千个孤儿文件
    （阶段十一复核 P11-003/P11-004）。
    """
    workspace = tempfile.mkdtemp(prefix='ds_pytest_')
    workspace_uploads = os.path.join(workspace, 'uploads')
    workspace_backups = os.path.join(workspace, 'backups')
    # 服务层在无 app_context 时回落到模块级默认值（例如直接调用
    # save_version_file 的单元测试），这里把默认值也指向临时目录，
    # 保证任何调用路径都不会写进真实 backend/uploads 与 backups/。
    restores = _redirect_default_folders(workspace_uploads, workspace_backups)
    application = create_app({
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': _mysql_uri(TEST_SYSTEM_DB),
        'SQLALCHEMY_BINDS': {DATASHARE_DB_BIND: _mysql_uri(TEST_DATA_DB)},
        'JWT_SECRET_KEY': 'pytest-only-jwt-secret-key-with-at-least-32-bytes',
        'JWT_ACCESS_TOKEN_EXPIRES': 3600,
        'ENABLE_TEST_ERROR_ROUTE': True,
        'UPLOAD_FOLDER': workspace_uploads,
        'BACKUP_FOLDER': workspace_backups,
    })
    with application.app_context():
        import backend.models  # noqa: F401  确保模型已注册

        db.drop_all()
        db.create_all()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()
    for module, name, value in restores:
        setattr(module, name, value)
    shutil.rmtree(workspace, ignore_errors=True)


@pytest.fixture()
def db_session(app):
    """
    每个用例使用独立事务，结束后整体回滚。

    说明：Flask-SQLAlchemy 默认按应用上下文隔离 Session，测试客户端
    发请求时会新建应用上下文，从而拿到另一个 Session 并直接提交。
    这里把 db.session 替换为绑定测试连接的固定作用域 Session，
    请求内的 commit 只会释放 SAVEPOINT，用例结束再整体回滚。
    """
    with app.app_context():
        connection = db.engine.connect()
        transaction = connection.begin()
        original_session = db.session
        factory = sessionmaker(
            bind=connection,
            join_transaction_mode='create_savepoint',
            expire_on_commit=False,
        )
        session = scoped_session(factory, scopefunc=lambda: 'pytest-db-session')
        db.session = session
        try:
            yield session
        finally:
            session.remove()
            transaction.rollback()
            connection.close()
            db.session = original_session


class GuardedClient:
    """
    测试客户端包装：任何 500 响应默认判失败。

    为什么需要它：`backend/errors.py` 的兜底会把未捕获异常转成 500 JSON，
    测试若只断言业务字段就发现不了"接口在炸"。阶段十一复核 P11-009/P11-010
    就是这类漏网。用例若**故意**验证 500 兜底，必须打 `@pytest.mark.allow_500`。

    实现上用 `__getattr__` 透传，避免把 FlaskClient 的全部方法抄一遍。
    """

    def __init__(self, client, allow_500):
        """保存底层客户端与是否允许 500。"""
        self._client = client
        self._allow_500 = allow_500

    def _check(self, response):
        """校验响应状态码，返回原响应以便链式调用。"""
        if response.status_code == 500 and not self._allow_500:
            body = response.get_data(as_text=True)[:2000]
            raise AssertionError(
                '接口返回 500（未捕获异常）：'
                f'{response.request.path if response.request else "?"}'
                + chr(10) + f'响应体：{body}'
                + chr(10) + '如为故意验证 500 兜底，请给用例加 @pytest.mark.allow_500'
            )
        return response

    def open(self, *args, **kwargs):
        """透传 open 并校验状态码。"""
        return self._check(self._client.open(*args, **kwargs))

    def __getattr__(self, name):
        """其余方法透传，并对返回响应的方法补校验。"""
        attribute = getattr(self._client, name)
        if not callable(attribute):
            return attribute

        def _wrapped(*args, **kwargs):
            result = attribute(*args, **kwargs)
            if hasattr(result, 'status_code'):
                return self._check(result)
            return result

        return _wrapped


@pytest.fixture()
def client(app, db_session, request):
    """测试客户端，与 db_session 共享同一事务；默认拦截 500 响应。"""
    allow_500 = request.node.get_closest_marker('allow_500') is not None
    return GuardedClient(app.test_client(), allow_500)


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
