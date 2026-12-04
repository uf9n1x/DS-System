"""审计日志保留与归档。

审计表只增不减会持续膨胀（阶段十一复核观察项，二期 B5-G1）。这里按保留期
先归档成压缩 CSV，再删除过期记录；**归档失败则不删**，避免"为了省空间把审计
记录弄丢"。
"""

import csv
import gzip
import os
from datetime import datetime, timedelta

from ..errors import ApiError
from ..extensions import db
from ..models.audit import AuditLog
from ..utils.paths import get_backup_folder

DEFAULT_RETENTION_DAYS = 180
ARCHIVE_DIRNAME = 'audit'
ARCHIVE_COLUMNS = (
    'id', 'created_at', 'user_id', 'username', 'action',
    'target_type', 'target_id', 'target_name', 'ip', 'detail',
)


def retention_days():
    """
    读取保留期配置。

    Returns:
        int: 保留天数；0 表示永不清理。
    """
    raw = os.getenv('AUDIT_RETENTION_DAYS')
    if raw is None or str(raw).strip() == '':
        return DEFAULT_RETENTION_DAYS
    try:
        days = int(str(raw).strip())
    except (TypeError, ValueError):
        return DEFAULT_RETENTION_DAYS
    return max(days, 0)


def archive_dir():
    """
    返回审计归档目录（与备份同根，运维只需管一处）。

    Returns:
        str: 目录绝对路径。
    """
    return os.path.join(get_backup_folder(), ARCHIVE_DIRNAME)


def _expired_query(days):
    """构造"早于截止时间"的查询。"""
    cutoff = datetime.now() - timedelta(days=days)
    return AuditLog.query.filter(AuditLog.created_at < cutoff)


def _write_archive(rows, moment):
    """
    把待删记录写成 gzip CSV。

    Args:
        rows: AuditLog 列表。
        moment: 归档时间，用于文件名。

    Returns:
        str: 归档文件绝对路径。
    """
    directory = archive_dir()
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, f'audit_{moment:%Y%m%d_%H%M%S}.csv.gz')
    with gzip.open(path, 'wt', encoding='utf-8', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(ARCHIVE_COLUMNS)
        for row in rows:
            writer.writerow([
                row.id,
                row.created_at.isoformat(sep=' ', timespec='seconds')
                if row.created_at else '',
                row.user_id,
                row.username or '',
                row.action,
                row.target_type or '',
                row.target_id,
                row.target_name or '',
                row.ip or '',
                row.detail if row.detail is not None else '',
            ])
    return path


def purge_audit_logs(days=None, dry_run=True):
    """
    按保留期归档并删除过期审计日志。

    Args:
        days: 保留天数；None 时读 `AUDIT_RETENTION_DAYS`（默认 180，0 表示不清理）。
        dry_run: True 只统计不删除（默认），False 才真正归档+删除。

    Returns:
        dict: archived（归档行数）、deleted（删除行数）、archive_path。

    Raises:
        ApiError: 归档写入失败时（此时一条都不删）。
    """
    retention = retention_days() if days is None else max(int(days), 0)
    if retention == 0:
        return {'archived': 0, 'deleted': 0, 'archive_path': None}

    query = _expired_query(retention)
    total = query.count()
    if total == 0:
        return {'archived': 0, 'deleted': 0, 'archive_path': None}
    if dry_run:
        return {'archived': total, 'deleted': 0, 'archive_path': None}

    rows = query.order_by(AuditLog.id.asc()).all()
    moment = datetime.now()
    try:
        path = _write_archive(rows, moment)
    except OSError as exc:
        raise ApiError(f'审计归档失败，未删除任何记录：{exc}', 500)

    ids = [row.id for row in rows]
    deleted = 0
    for start in range(0, len(ids), 500):
        chunk = ids[start:start + 500]
        deleted += AuditLog.query.filter(AuditLog.id.in_(chunk)).delete(
            synchronize_session=False
        )
    db.session.commit()
    return {
        'archived': len(rows),
        'deleted': deleted,
        'archive_path': path,
    }
