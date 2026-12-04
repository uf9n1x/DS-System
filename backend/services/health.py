"""数据库、目录与备份工具的轻量健康检查。"""

import os
import uuid

from sqlalchemy import inspect, text

from ..extensions import db
from ..utils.paths import get_backup_folder, get_upload_folder
from .backup import MYSQLDUMP
from .schema import LEGACY_TABLES, REQUIRED_TABLES


def _table_names():
    """返回系统库当前表名集合。"""
    return set(inspect(db.engine).get_table_names())


def _check_writable(path):
    """
    检查目录是否可写。

    Args:
        path: 目标目录。

    Returns:
        str: ok 或错误说明。
    """
    probe = os.path.join(path, f'.health_{uuid.uuid4().hex}')
    try:
        os.makedirs(path, exist_ok=True)
        with open(probe, 'w', encoding='utf-8') as handle:
            handle.write('ok')
        os.remove(probe)
        return 'ok'
    except Exception as exc:
        return f'error: {exc}'


def collect_health():
    """
    收集当前进程的健康状态。

    Returns:
        dict: service/status/checks 结构。
    """
    checks = {}
    try:
        db.session.execute(text('SELECT 1'))
        checks['db'] = 'ok'
    except Exception as exc:
        checks['db'] = f'error: {exc}'

    try:
        tables = _table_names()
    except Exception as exc:
        tables = set()
        checks['tables'] = f'error: {exc}'
    else:
        missing = sorted(REQUIRED_TABLES - tables)
        checks['tables'] = 'ok' if not missing else f'missing: {", ".join(missing)}'

    checks['legacy_tables'] = sorted(LEGACY_TABLES & tables)
    checks['uploads'] = _check_writable(get_upload_folder())
    checks['backups'] = _check_writable(get_backup_folder())
    checks['mysqldump'] = (
        'ok' if os.path.exists(MYSQLDUMP) else f'missing: {MYSQLDUMP}'
    )

    required_ok = (
        checks['db'] == 'ok'
        and checks['tables'] == 'ok'
        and checks['uploads'] == 'ok'
        and checks['backups'] == 'ok'
        and checks['mysqldump'] == 'ok'
        and not checks['legacy_tables']
    )
    return {
        'service': 'ds-system',
        'status': 'healthy' if required_ok else 'degraded',
        'checks': checks,
    }
