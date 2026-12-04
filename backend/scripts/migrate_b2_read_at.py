r"""B2 迁移：notifications 增加 read_at 并回填存量已读记录。

幂等：列已存在则跳过建列；回填只处理 `is_read=1 AND read_at IS NULL`。

用法::

    .venv\Scripts\python.exe -m backend.scripts.migrate_b2_read_at --dry-run
    .venv\Scripts\python.exe -m backend.scripts.migrate_b2_read_at --apply
    .venv\Scripts\python.exe -m backend.scripts.migrate_b2_read_at --apply --reset
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)
))))

from sqlalchemy import inspect, text

from backend.app import create_app
from backend.extensions import db

COLUMN = 'read_at'
TABLE = 'notifications'


def column_exists():
    """
    检查 read_at 列是否已存在。

    Returns:
        bool: 存在为 True。
    """
    columns = {item['name'] for item in inspect(db.engine).get_columns(TABLE)}
    return COLUMN in columns


def count_pending():
    """
    统计需要回填的行数。

    Returns:
        int: `is_read=1 AND read_at IS NULL` 的行数。
    """
    # 用 engine 而不是 ORM session：session 会开启并保持一个 REPEATABLE READ
    # 事务快照，导致后续独立连接的 UPDATE 在本进程里"看不见"，难排查。
    with db.engine.connect() as connection:
        result = connection.execute(text(
            f'SELECT COUNT(*) FROM `{TABLE}` '
            f'WHERE is_read = 1 AND `{COLUMN}` IS NULL'
        )).scalar()
    return int(result or 0)


def run(dry_run=True, reset=False):
    """
    执行迁移。

    Args:
        dry_run: True 只报告计划。
        reset: True 先把已读记录的 read_at 全部置空（重新回填）。

    Returns:
        dict: 各步骤结果。
    """
    exists_before = column_exists()
    result = {
        'column_present': exists_before,
        'column_created': False,
        'pending_before': 0,
        'backfilled': 0,
        'reset': bool(reset),
        'dry_run': bool(dry_run),
    }

    if not exists_before and dry_run:
        with db.engine.connect() as connection:
            result['pending_before'] = int(connection.execute(text(
                f'SELECT COUNT(*) FROM `{TABLE}` WHERE is_read = 1'
            )).scalar() or 0)
        return result

    if not exists_before:
        with db.engine.begin() as connection:
            connection.execute(text(
                f'ALTER TABLE `{TABLE}` ADD COLUMN `{COLUMN}` DATETIME NULL '
                'COMMENT "首次标记已读的时间；未读为 NULL"'
            ))
        result['column_created'] = True
        result['column_present'] = True

    if reset and not dry_run:
        with db.engine.begin() as connection:
            connection.execute(text(
                f'UPDATE `{TABLE}` SET `{COLUMN}` = NULL WHERE is_read = 1'
            ))

    result['pending_before'] = count_pending()
    if dry_run:
        return result

    # 回填策略：存量无法还原真实阅读时间，保守取 created_at（视为"收到即读"）
    with db.engine.begin() as connection:
        affected = connection.execute(text(
            f'UPDATE `{TABLE}` SET `{COLUMN}` = created_at '
            f'WHERE is_read = 1 AND `{COLUMN}` IS NULL'
        )).rowcount
    result['backfilled'] = int(affected or 0)
    return result


def main():
    """命令行入口。"""
    parser = argparse.ArgumentParser(description='B2 通知 read_at 迁移')
    parser.add_argument('--dry-run', action='store_true', help='只报告，不写库（默认）')
    parser.add_argument('--apply', action='store_true', help='真正执行')
    parser.add_argument('--reset', action='store_true',
                        help='先把已读记录的 read_at 置空再回填')
    args = parser.parse_args()
    dry_run = not args.apply

    application = create_app({'DISABLE_SCHEDULER': True})
    with application.app_context():
        if not inspect(db.engine).has_table(TABLE):
            print(f'表 {TABLE} 不存在，请先执行 init_db')
            return 1
        result = run(dry_run=dry_run, reset=args.reset)

    mode = '预览（未写库，加 --apply 执行）' if dry_run else '已执行'
    print(f'{mode}：')
    if result['column_created']:
        column_state = '本次新建'
    elif result['column_present'] or result['dry_run']:
        column_state = '已存在' if result['column_present'] else '待新建（缺少该列）'
    else:
        column_state = '未知'
    print(f'  read_at 列状态：{column_state}')
    if result['reset']:
        print('  已按 --reset 先清空已读记录的时间')
    print(f'  待回填条数：{result["pending_before"]}')
    if not dry_run:
        print(f'  实际回填条数：{result["backfilled"]}')
        print('  回填策略：read_at = created_at（存量无法还原真实阅读时间）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
