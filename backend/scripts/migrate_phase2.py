"""第二阶段迁移：废弃旧数据共享表，建立新元数据表。"""

import argparse
import sys

from sqlalchemy import text

from backend.app import create_app
from backend.extensions import db


def drop_legacy_tables():
    """
    删除旧的 table_metadata 与 table_access 表。

    Returns:
        list[str]: 实际删除的表名。
    """
    removed = []
    with db.engine.begin() as connection:
        existing = {
            row[0] for row in connection.execute(text('SHOW TABLES'))
        }
        for name in ('table_access', 'table_metadata', 'files'):
            if name in existing:
                connection.execute(text(f'DROP TABLE `{name}`'))
                removed.append(name)
    return removed


def main():
    """执行迁移。"""
    parser = argparse.ArgumentParser(description='第二阶段数据库迁移')
    parser.add_argument('--yes', action='store_true', help='跳过确认')
    args = parser.parse_args()
    if not args.yes:
        answer = input('将删除旧表 table_metadata / table_access / files，输入 YES 继续：')
        if answer != 'YES':
            print('已取消')
            return 1

    app = create_app()
    with app.app_context():
        removed = drop_legacy_tables()
        db.create_all()
        print(f'已删除旧表：{", ".join(removed) or "无"}')
        print('新元数据表已建立')
    return 0


if __name__ == '__main__':
    sys.exit(main())
