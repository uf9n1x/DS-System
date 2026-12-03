"""显式清理一期遗留表。"""

import argparse
import sys

from sqlalchemy import inspect, text

from backend.app import create_app
from backend.extensions import db

LEGACY_TABLES = {'files', 'table_access', 'table_metadata'}


def legacy_table_counts():
    """
    统计当前系统库中存在的旧表及行数。

    Returns:
        dict[str, int]: 旧表名到行数的映射；没有旧表时返回空字典。
    """
    existing = set(inspect(db.engine).get_table_names())
    names = sorted(LEGACY_TABLES & existing)
    if not names:
        return {}
    counts = {}
    with db.engine.connect() as connection:
        for name in names:
            counts[name] = connection.execute(
                text(f'SELECT COUNT(*) FROM `{name}`')
            ).scalar_one()
    return counts


def drop_legacy_tables():
    """
    删除白名单内的旧表。

    Returns:
        list[str]: 实际删除的表名，按字母排序。
    """
    counts = legacy_table_counts()
    if not counts:
        return []
    with db.engine.begin() as connection:
        for name in counts:
            connection.execute(text(f'DROP TABLE `{name}`'))
    return sorted(counts)


def main():
    """
    执行旧表清理。

    Returns:
        int: 进程退出码。
    """
    parser = argparse.ArgumentParser(description='清理 DS-System 一期旧表')
    parser.add_argument('--yes', action='store_true', help='跳过确认')
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        counts = legacy_table_counts()
        if not counts:
            print('没有需要清理的旧表')
            return 0

        print('将删除以下旧表：')
        for name, count in counts.items():
            print(f'  {name}: {count} 行')
        if not args.yes:
            print('请先执行：.venv\\Scripts\\python.exe -m backend.scripts.backup_cli')
            answer = input('此操作不可恢复，输入 YES 继续：')
            if answer != 'YES':
                print('已取消')
                return 1

        removed = drop_legacy_tables()
        print(f'已删除旧表：{", ".join(removed)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
