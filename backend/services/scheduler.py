"""APScheduler 定时任务：回收站清理、每日备份、审计归档。"""

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from .audit_retention import purge_audit_logs
from .backup import create_backup, prune_old_backups
from .recycle_bin import purge_expired

LOGGER = logging.getLogger(__name__)


def run_daily_maintenance():
    """
    执行每日维护：清回收站、备份、清旧备份。

    Returns:
        dict: 各步骤结果或错误。
    """
    result = {'purged': 0, 'backup': None, 'pruned': 0, 'audited': None}
    try:
        result['purged'] = purge_expired(days=30)
    except Exception as exc:
        LOGGER.exception('回收站清理失败')
        result['purge_error'] = str(exc)
    try:
        result['backup'] = create_backup()
    except Exception as exc:
        LOGGER.exception('每日备份失败')
        result['backup_error'] = str(exc)
    try:
        result['pruned'] = prune_old_backups()
    except Exception as exc:
        LOGGER.exception('旧备份清理失败')
        result['prune_error'] = str(exc)
    # 审计归档放在最后：它最可能与磁盘/权限相关，失败不应影响前面三步
    try:
        result['audited'] = purge_audit_logs(dry_run=False)
    except Exception as exc:
        LOGGER.exception('审计日志归档失败')
        result['audit_error'] = str(exc)
    return result


def build_scheduler():
    """
    构建调度器并注册三个任务。

    Returns:
        BackgroundScheduler: 未启动的调度器。
    """
    scheduler = BackgroundScheduler(timezone='Asia/Shanghai')
    scheduler.add_job(
        purge_expired,
        CronTrigger(hour=3, minute=0),
        id='purge_recycle_bin',
        kwargs={'days': 30},
        replace_existing=True,
    )
    scheduler.add_job(
        create_backup,
        CronTrigger(hour=2, minute=0),
        id='daily_backup',
        replace_existing=True,
    )
    scheduler.add_job(
        prune_old_backups,
        CronTrigger(hour=4, minute=0),
        id='prune_backups',
        replace_existing=True,
    )
    scheduler.add_job(
        purge_audit_logs,
        CronTrigger(hour=5, minute=0),
        id='purge_audit_logs',
        kwargs={'dry_run': False},
        replace_existing=True,
    )
    return scheduler


def start_scheduler(app):
    """
    在应用进程中启动调度器，避免调试重载时重复启动。

    Args:
        app: Flask 应用。

    Returns:
        BackgroundScheduler | None: 已启动的调度器。
    """
    if app.config.get('TESTING') or app.config.get('DISABLE_SCHEDULER'):
        return None
    scheduler = build_scheduler()
    scheduler.start()
    app.extensions['scheduler'] = scheduler
    LOGGER.info('定时任务已启动')
    return scheduler
