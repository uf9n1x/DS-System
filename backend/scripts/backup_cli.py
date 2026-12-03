"""任务计划调用的备份命令。"""

import sys

from backend.services.backup import create_backup, prune_old_backups


def main():
    """执行备份与清理，返回进程退出码。"""
    try:
        path = create_backup()
        removed = prune_old_backups()
        print(f'备份完成：{path}')
        print(f'清理旧备份：{removed} 个')
        return 0
    except Exception as exc:
        print(f'备份失败：{exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
