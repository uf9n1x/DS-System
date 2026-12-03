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
        import backend.models  # noqa: F401  确保全部模型已注册

        db.create_all()
        ensure_admin()
    print('数据库初始化完成')
    return 0


if __name__ == '__main__':
    sys.exit(main())
