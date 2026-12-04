"""pytest 公共夹具：独立测试库、事务回滚、用户与登录。"""

import os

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


@pytest.fixture(scope='session')
def app(prepare_databases):
    """创建测试应用，并重建全部系统表。"""
    application = create_app({
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': _mysql_uri(TEST_SYSTEM_DB),
        'SQLALCHEMY_BINDS': {DATASHARE_DB_BIND: _mysql_uri(TEST_DATA_DB)},
        'JWT_SECRET_KEY': 'pytest-only-jwt-secret-key-with-at-least-32-bytes',
        'JWT_ACCESS_TOKEN_EXPIRES': 3600,
        'ENABLE_TEST_ERROR_ROUTE': True,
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
