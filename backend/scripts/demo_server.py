"""演示环境后端：复用演示库与演示上传目录，不重建、不清空任何数据。

与 `run_e2e_server.py` 的区别：E2E 启动器每次都会 DROP 并重建数据库，
演示启动器只读现有数据，适合给客户或同事长期访问。

默认监听 0.0.0.0:5010，便于局域网内其他机器访问；库名必须以 `_demo_test`
结尾，防止误连业务库。
"""

import os
import sys

from waitress import serve

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from backend.app import create_app
from backend.config import DATASHARE_DB_BIND, DB_CONFIG
from backend.scripts._guard import UnsafeDatabaseError, assert_throwaway_pair
from backend.utils.db import build_mysql_uri

SYSTEM_DB = os.getenv('DEMO_SYSTEM_DB', 'ds_system_demo_test')
DATA_DB = os.getenv('DEMO_DATA_DB', 'ds_data_demo_test')
UPLOAD_FOLDER = os.getenv(
    'DEMO_UPLOAD_FOLDER',
    os.path.join(ROOT, 'backend', 'uploads_demo_test'),
)
HOST = os.getenv('DEMO_HOST', '0.0.0.0')
PORT = int(os.getenv('DEMO_PORT', '5010'))
THREADS = int(os.getenv('DEMO_THREADS', '8'))


def database_config(name):
    """基于业务库连接信息派生演示库配置。

    Args:
        name: 演示库名。

    Returns:
        dict: 可直接交给 build_mysql_uri 的配置。
    """
    return dict(DB_CONFIG, database=name)


def create_demo_app():
    """创建绑定演示双库的应用实例。

    Raises:
        UnsafeDatabaseError: 库名不是一次性库时，在建立连接前就拒绝。

    Returns:
        Flask: 演示应用实例。
    """
    assert_throwaway_pair(SYSTEM_DB, DATA_DB, '演示环境启动')
    return create_app({
        'SQLALCHEMY_DATABASE_URI': build_mysql_uri(database_config(SYSTEM_DB)),
        'SQLALCHEMY_BINDS': {
            DATASHARE_DB_BIND: build_mysql_uri(database_config(DATA_DB)),
        },
        'DISABLE_SCHEDULER': True,
        'UPLOAD_FOLDER': UPLOAD_FOLDER,
    })


def main():
    """启动演示服务。

    Returns:
        int: 库名不安全时返回 2，正常退出返回 0。
    """
    try:
        app = create_demo_app()
    except UnsafeDatabaseError as error:
        print(f'演示环境启动失败：{error}', file=sys.stderr)
        return 2
    print(
        f'演示后端启动于 http://{HOST}:{PORT}，'
        f'库 {SYSTEM_DB}/{DATA_DB}，上传 {UPLOAD_FOLDER}'
    )
    serve(app, host=HOST, port=PORT, threads=THREADS, ident='DS-System-Demo')
    return 0


if __name__ == '__main__':
    sys.exit(main())
