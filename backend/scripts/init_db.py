"""建库、建表与初始管理员脚本。"""

import argparse
import os
import sys

import pymysql

from backend.app import create_app
from backend.config import DATASHARE_DB_CONFIG, DB_CONFIG
from backend.extensions import db
from backend.models.user import User
from backend.scripts._guard import UnsafeDatabaseError
from backend.scripts.cleanup_legacy import LEGACY_TABLES
from backend.utils.auth import hash_password


def ensure_database(config, reset=False, allow_reset=False):
    """
    创建或重建单个数据库。

    `reset=True` 必须先显式传 `allow_reset=True`，且目标库必须是一次性库；
    否则不建立任何连接直接拒绝（防误删业务库，阶段十二 Task2）。

    Args:
        config: 数据库配置字典。
        reset: 为 True 时先 DROP 再创建。
        allow_reset: 确认允许重建，调用方显式传入。

    Raises:
        UnsafeDatabaseError: reset=True 但未显式允许。
    """
    if reset and not allow_reset:
        raise UnsafeDatabaseError(
            f"重建 `{config.get('database')}` 被拒绝：必须显式传入 allow_reset=True"
        )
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
                "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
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


def check_schema():
    """
    只读检查两个库的表清单、旧表残留与管理员数量。

    Returns:
        int: 进程退出码；发现旧表或库缺失时返回 1。
    """
    connection = pymysql.connect(
        host=DB_CONFIG['host'],
        port=DB_CONFIG['port'],
        user=DB_CONFIG['user'],
        password=DB_CONFIG['password'],
        charset='utf8mb4',
        autocommit=True,
    )
    exit_code = 0
    try:
        with connection.cursor() as cursor:
            for config in (DB_CONFIG, DATASHARE_DB_CONFIG):
                name = config['database']
                cursor.execute(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema=%s ORDER BY table_name",
                    (name,),
                )
                tables = [row[0] for row in cursor.fetchall()]
                if not tables:
                    print(f'{name}: 数据库不存在或没有表')
                    exit_code = 1
                    continue

                print(f'{name}: {len(tables)} 张表')
                print(f'  {", ".join(tables)}')
                if name != DB_CONFIG['database']:
                    continue

                legacy = sorted(set(tables) & LEGACY_TABLES)
                if legacy:
                    print(f'  旧表残留: {", ".join(legacy)}')
                    exit_code = 1
                if 'users' in tables:
                    cursor.execute(
                        f"SELECT COUNT(*) FROM `{name}`.`users` "
                        "WHERE role='admin'"
                    )
                    print(f'  管理员数量: {cursor.fetchone()[0]}')
                else:
                    print('  管理员数量: 0（users 表不存在）')
    finally:
        connection.close()
    return exit_code


def main():
    """解析参数并执行建库建表。"""
    parser = argparse.ArgumentParser(description='初始化 DS-System 数据库')
    parser.add_argument('--reset', action='store_true', help='删除并重建两个数据库')
    parser.add_argument('--yes', action='store_true', help='跳过 reset 确认')
    parser.add_argument('--check', action='store_true', help='只读检查表与旧表残留')
    args = parser.parse_args()

    if args.check:
        return check_schema()

    if args.reset and not args.yes:
        answer = input('将删除 ds_system 与 ds_data，输入 YES 继续：')
        if answer != 'YES':
            print('已取消')
            return 1

    ensure_database(DB_CONFIG, reset=args.reset, allow_reset=args.reset)
    ensure_database(DATASHARE_DB_CONFIG, reset=args.reset, allow_reset=args.reset)

    app = create_app()
    with app.app_context():
        import backend.models  # noqa: F401  确保全部模型已注册

        db.create_all()
        ensure_admin()
    print('数据库初始化完成')
    return 0


if __name__ == '__main__':
    sys.exit(main())
