"""数据库与上传目录备份。"""

import os
import subprocess
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

from ..config import DATASHARE_DB_CONFIG, DB_CONFIG, UPLOAD_FOLDER
from ..errors import ApiError

BACKUP_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    'backups',
)
MYSQLDUMP = os.getenv(
    'MYSQLDUMP_PATH',
    r'D:\Mytools\Web_tools\App_Databases\mysql8\bin\mysqldump.exe',
)
KEEP_DAYS = 30


def backup_filename(moment=None):
    """
    生成备份文件名。

    Args:
        moment: 时间点，缺省为当前时间。

    Returns:
        str: ds_backup_YYYYMMDD_HHMMSS.zip。
    """
    moment = moment or datetime.now()
    return f'ds_backup_{moment:%Y%m%d_%H%M%S}.zip'


def dump_database(config, target_path):
    """
    用 mysqldump 导出一个库。

    Args:
        config: 数据库配置字典。
        target_path: 输出 SQL 路径。
    """
    if not os.path.exists(MYSQLDUMP):
        raise ApiError(f'找不到 mysqldump：{MYSQLDUMP}', 500)
    command = [
        MYSQLDUMP,
        f"--host={config['host']}",
        f"--port={config['port']}",
        f"--user={config['user']}",
        f"--password={config['password']}",
        '--single-transaction',
        '--routines',
        '--events',
        '--default-character-set=utf8mb4',
        '--result-file',
        str(target_path),
        config['database'],
    ]
    result = subprocess.run(
        command, capture_output=True, text=True, timeout=1800
    )
    if result.returncode != 0:
        raise ApiError(f'mysqldump 失败：{result.stderr.strip()[:500]}', 500)


def _add_uploads(archive, upload_root):
    """
    把上传目录写入 zip。

    Args:
        archive: 已打开的 ZipFile。
        upload_root: 上传目录根路径。
    """
    if not os.path.isdir(upload_root):
        return
    for root, _, files in os.walk(upload_root):
        for name in files:
            absolute = os.path.join(root, name)
            relative = os.path.relpath(absolute, upload_root)
            archive.write(absolute, os.path.join('uploads', relative))


def create_backup():
    """
    生成一份完整备份 zip。

    Returns:
        str: 备份文件绝对路径。
    """
    os.makedirs(BACKUP_DIR, exist_ok=True)
    moment = datetime.now()
    target = os.path.join(BACKUP_DIR, backup_filename(moment))
    system_sql = Path(BACKUP_DIR) / f'.{moment:%Y%m%d%H%M%S}_system.sql'
    data_sql = Path(BACKUP_DIR) / f'.{moment:%Y%m%d%H%M%S}_data.sql'
    try:
        dump_database(DB_CONFIG, system_sql)
        dump_database(DATASHARE_DB_CONFIG, data_sql)
        with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.write(system_sql, 'ds_system.sql')
            archive.write(data_sql, 'ds_data.sql')
            _add_uploads(archive, UPLOAD_FOLDER)
    except Exception as exc:
        for path in (target, system_sql, data_sql):
            if os.path.exists(path):
                os.remove(path)
        if isinstance(exc, ApiError):
            raise
        raise ApiError(f'备份失败：{exc}', 500)
    finally:
        for path in (system_sql, data_sql):
            if os.path.exists(path):
                os.remove(path)
    return target


def prune_old_backups(keep_days=KEEP_DAYS):
    """
    清理超过保留期的备份。

    Args:
        keep_days: 保留天数。

    Returns:
        int: 删除的文件数。
    """
    if not os.path.isdir(BACKUP_DIR):
        return 0
    cutoff = (datetime.now() - timedelta(days=keep_days)).timestamp()
    removed = 0
    for name in os.listdir(BACKUP_DIR):
        if not name.endswith('.zip'):
            continue
        path = os.path.join(BACKUP_DIR, name)
        if os.path.getmtime(path) < cutoff:
            os.remove(path)
            removed += 1
    return removed


def list_backups():
    """
    列出全部备份文件，按时间倒序。

    Returns:
        list[dict]: 文件名、大小与时间。
    """
    if not os.path.isdir(BACKUP_DIR):
        return []
    items = []
    for name in os.listdir(BACKUP_DIR):
        if not name.endswith('.zip'):
            continue
        path = os.path.join(BACKUP_DIR, name)
        items.append({
            'name': name,
            'size': os.path.getsize(path),
            'created_at': datetime.fromtimestamp(
                os.path.getmtime(path)
            ).isoformat(),
        })
    return sorted(items, key=lambda item: item['created_at'], reverse=True)
