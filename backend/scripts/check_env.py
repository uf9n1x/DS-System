"""启动自检：数据库、目录、备份工具与旧表残留。"""

import os
import sys

from backend.app import create_app
from backend.services.health import collect_health

NSSM_PATH = os.getenv('NSSM_PATH', r'C:\Tools\nssm\nssm.exe')


def main():
    """
    执行启动自检。

    Returns:
        int: 全部必需项通过时返回 0，否则返回 1。
    """
    app = create_app()
    with app.app_context():
        report = collect_health()
        print(f"服务状态：{report['status']}")
        for name, value in report['checks'].items():
            print(f'  {name}: {value}')
        nssm = 'ok' if os.path.exists(NSSM_PATH) else f'missing: {NSSM_PATH}'
        print(f'  nssm: {nssm}（仅生产部署需要）')
        return 0 if report['status'] == 'healthy' else 1


if __name__ == '__main__':
    sys.exit(main())
