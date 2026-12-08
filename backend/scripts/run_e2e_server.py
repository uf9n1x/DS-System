"""E2E 专用后端：重建独立库、初始化管理员并启动 waitress。"""

import os
import sys

from waitress import serve

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)
))))

from backend.app import create_app
from backend.config import DATASHARE_DB_BIND, DB_CONFIG
from backend.extensions import db
from backend.models.user import User
from backend.scripts._guard import UnsafeDatabaseError, assert_throwaway_pair
from backend.utils.auth import hash_password
from backend.utils.db import build_mysql_uri
from backend.scripts.init_db import ensure_database

E2E_SYSTEM_DB = os.getenv('E2E_SYSTEM_DB', 'ds_system_e2e')
E2E_DATA_DB = os.getenv('E2E_DATA_DB', 'ds_data_e2e')
E2E_ADMIN_USERNAME = os.getenv('E2E_ADMIN_USERNAME', 'admin')
E2E_ADMIN_PASSWORD = os.getenv('DS_ADMIN_PASSWORD')
# E2E 必须使用独立上传目录：清理按节点名删除文档时，不能触碰业务 uploads
E2E_UPLOAD_FOLDER = os.getenv(
    'E2E_UPLOAD_FOLDER',
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)
        ))),
        'backend',
        'uploads_e2e',
    ),
)


def _database_config(name):
    """基于业务库连接信息派生 E2E 库配置。"""
    return dict(DB_CONFIG, database=name)


def _create_app():
    """创建绑定 E2E 双库的应用实例。"""
    return create_app({
        'SQLALCHEMY_DATABASE_URI': build_mysql_uri(_database_config(E2E_SYSTEM_DB)),
        'SQLALCHEMY_BINDS': {
            DATASHARE_DB_BIND: build_mysql_uri(_database_config(E2E_DATA_DB)),
        },
        'UPLOAD_FOLDER': E2E_UPLOAD_FOLDER,
        'DISABLE_SCHEDULER': True,
    })


def reset_databases():
    """删除并重建 E2E 双库，保证每轮从干净状态开始。

    Raises:
        UnsafeDatabaseError: 目标库不是一次性库（防误删业务库）。
    """
    assert_throwaway_pair(E2E_SYSTEM_DB, E2E_DATA_DB, 'E2E 重建')
    ensure_database(_database_config(E2E_SYSTEM_DB), reset=True, allow_reset=True)
    ensure_database(_database_config(E2E_DATA_DB), reset=True, allow_reset=True)


def ensure_admin():
    """确保 E2E 库中存在可登录管理员。"""
    if not E2E_ADMIN_PASSWORD:
        raise RuntimeError('必须设置 DS_ADMIN_PASSWORD 才能启动 E2E 后端')
    admin = User.query.filter_by(username=E2E_ADMIN_USERNAME).first()
    if admin is None:
        admin = User(
            username=E2E_ADMIN_USERNAME,
            password_hash=hash_password(E2E_ADMIN_PASSWORD),
            role='admin',
            status='active',
            must_change_password=False,
        )
        db.session.add(admin)
    else:
        admin.password_hash = hash_password(E2E_ADMIN_PASSWORD)
        admin.status = 'active'
        admin.must_change_password = False
    db.session.commit()


def main():
    """重建库、建表、建管理员并启动 5002 端口。

    Returns:
        int: 退出码；库名不是一次性库时返回 2。
    """
    try:
        reset_databases()
    except UnsafeDatabaseError as error:
        print(f'E2E 启动失败：{error}', file=sys.stderr)
        return 2
    application = _create_app()
    with application.app_context():
        import backend.models  # noqa: F401  确保全部模型已注册

        db.create_all()
        ensure_admin()
    host = os.getenv('E2E_APP_HOST', '127.0.0.1')
    port = int(os.getenv('E2E_APP_PORT', '5002'))
    print(f'E2E 后端启动于 http://{host}:{port}，库 {E2E_SYSTEM_DB}/{E2E_DATA_DB}')
    serve(application, host=host, port=port, threads=4, ident='DS-System-E2E')
    return 0


if __name__ == '__main__':
    sys.exit(main())
