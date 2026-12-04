"""审计日志归档/清理命令行入口（默认 dry-run）。"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)
))))

from backend.app import create_app
from backend.services.audit_retention import purge_audit_logs, retention_days


def main():
    """
    执行审计清理并输出统计。

    Returns:
        int: 退出码。
    """
    parser = argparse.ArgumentParser(
        description='归档并清理超期审计日志（默认只预览）'
    )
    parser.add_argument(
        '--days', type=int, default=None,
        help='保留天数；缺省读 AUDIT_RETENTION_DAYS（0 表示不清理）',
    )
    parser.add_argument(
        '--apply', action='store_true',
        help='真正执行归档与删除；缺省只预览统计',
    )
    args = parser.parse_args()

    application = create_app({
        'DISABLE_SCHEDULER': True,
    })
    with application.app_context():
        effective = retention_days() if args.days is None else args.days
        result = purge_audit_logs(days=args.days, dry_run=not args.apply)
        if effective == 0:
            print('保留期为 0（永不清理），未做任何操作')
            return 0
        mode = '已执行' if args.apply else '预览（未删除，加 --apply 执行）'
        print(
            f'{mode}：保留 {effective} 天，归档 {result["archived"]} 行，'
            f'删除 {result["deleted"]} 行'
        )
        if result['archive_path']:
            print(f'归档文件：{result["archive_path"]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
