"""数据库、目录、备份与容量的轻量健康检查。"""

import os
import shutil
import time
import uuid
from datetime import datetime

from sqlalchemy import inspect, text

from ..extensions import db
from ..models.audit import AuditLog
from ..utils.paths import get_backup_folder, get_upload_folder
from .backup import MYSQLDUMP
from .schema import LEGACY_TABLES, REQUIRED_TABLES

# 阈值默认值；均可用环境变量覆盖（二期 B5-G3）
DEFAULT_MIN_DISK_GB = 2
DEFAULT_MAX_BACKUP_AGE_HOURS = 48
DEFAULT_MAX_AUDIT_ROWS = 1_000_000


def _env_number(name, default, cast=float):
    """
    读取数值型环境变量，非法值回落默认。

    Args:
        name: 环境变量名。
        default: 默认值。
        cast: 转换函数（int/float）。

    Returns:
        int | float: 生效阈值。
    """
    raw = os.getenv(name)
    if raw is None or str(raw).strip() == '':
        return default
    try:
        return cast(str(raw).strip())
    except (TypeError, ValueError):
        return default


def _check_disk_free():
    """
    检查备份目录所在磁盘可用空间。

    Returns:
        str: ok 或 "low: 1.2GB < 2GB" 形式的说明。
    """
    folder = get_backup_folder()
    try:
        os.makedirs(folder, exist_ok=True)
        usage = shutil.disk_usage(folder)
    except Exception as exc:
        return f'error: {exc}'
    minimum = _env_number('HEALTH_MIN_DISK_GB', DEFAULT_MIN_DISK_GB) * 1024 ** 3
    if usage.free < minimum:
        return f'low: {usage.free / 1024 ** 3:.1f}GB < {minimum / 1024 ** 3:.1f}GB'
    return 'ok'


def _check_backup_age():
    """
    检查最新备份的年龄。

    区分两种"没有备份"：
    - `warn:` 首次部署尚无备份（正常，不降级，否则部署探活会 503）；
    - `stale:` 有备份但太旧（真实风险，降级）。

    Returns:
        str: ok / "warn: ..." / "stale: 72h > 48h"。
    """
    folder = get_backup_folder()
    if not os.path.isdir(folder):
        return f'warn: 备份目录尚不存在（{folder}）'
    files = [
        os.path.join(folder, name)
        for name in os.listdir(folder)
        if name.endswith('.zip')
    ]
    if not files:
        return 'warn: 尚无备份文件（首次部署可忽略）'
    newest = max(files, key=os.path.getmtime)
    hours = (time.time() - os.path.getmtime(newest)) / 3600
    limit = _env_number(
        'HEALTH_MAX_BACKUP_AGE_HOURS', DEFAULT_MAX_BACKUP_AGE_HOURS
    )
    if hours > limit:
        return f'stale: {hours:.1f}h > {limit:.0f}h'
    return 'ok'


def _check_audit_rows():
    """
    检查审计表体量（超量说明归档策略没跑或被关掉）。

    Returns:
        str: ok 或 "large: 1200000 > 1000000" / "error: ..."。
    """
    try:
        rows = db.session.query(AuditLog.id).count()
    except Exception as exc:
        return f'error: {exc}'
    limit = _env_number('HEALTH_MAX_AUDIT_ROWS', DEFAULT_MAX_AUDIT_ROWS, int)
    if rows > limit:
        return f'large: {rows} > {limit}'
    return 'ok'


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


def value_is_fatal(value):
    """公开版本：供健康检查组装 warnings 时判断某项是否需要提醒。

    Args:
        value: 单项检查结果字符串。

    Returns:
        bool: 非 ok 且非 warn: 前缀时为 True。
    """
    return _is_fatal(value)


def _is_fatal(value):
    """
    判断某项检查是否应把服务打到 degraded。

    `warn:` 前缀表示"值得注意但不影响可用性"（如首次部署还没备份）。

    Args:
        value: 检查结果字符串。

    Returns:
        bool: True 表示该失败应降级。
    """
    return value != 'ok' and not str(value).startswith('warn:')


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
    checks['disk_free'] = _check_disk_free()
    checks['backup_age'] = _check_backup_age()
    checks['audit_rows'] = _check_audit_rows()

    # 可用性口径（决定 HTTP 200/503）：只包含"服务现在能不能用"。
    # 备份过期、审计积压、磁盘偏紧都属于运维待办，会在下方进入 warnings，
    # 但不允许让探活返回 503 —— 否则 E2E 前置探测与部署探活会被
    # "昨天忘了备份"这类运维事项直接打死（2026-12-07 实测踩到）。
    required_ok = (
        checks['db'] == 'ok'
        and checks['tables'] == 'ok'
        and checks['uploads'] == 'ok'
        and checks['backups'] == 'ok'
        and checks['mysqldump'] == 'ok'
        and not checks['legacy_tables']
    )

    warnings = [
        f'{key}: {checks[key]}'
        for key in ('disk_free', 'backup_age', 'audit_rows')
        if value_is_fatal(checks[key])
    ]
    return {
        'service': 'ds-system',
        'status': 'healthy' if required_ok else 'degraded',
        'checks': checks,
        'warnings': warnings,
    }
