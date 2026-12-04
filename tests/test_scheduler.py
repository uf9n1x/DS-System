"""定时任务注册与执行测试。"""

from backend.services.scheduler import build_scheduler, run_daily_maintenance


def test_scheduler_registers_four_jobs(app):
    """调度器注册回收站清理、备份、备份清理与审计归档四个任务。"""
    scheduler = build_scheduler()
    jobs = {job.id for job in scheduler.get_jobs()}

    assert jobs == {
        'purge_recycle_bin', 'daily_backup', 'prune_backups', 'purge_audit_logs',
    }


def test_daily_maintenance_runs_all_steps(app, monkeypatch):
    """维护任务依次执行回收站清理、备份与旧备份清理。"""
    calls = []
    monkeypatch.setattr(
        'backend.services.scheduler.purge_expired',
        lambda days: calls.append(('purge', days)) or 2,
    )
    monkeypatch.setattr(
        'backend.services.scheduler.create_backup',
        lambda: calls.append(('backup', None)) or 'x.zip',
    )
    monkeypatch.setattr(
        'backend.services.scheduler.prune_old_backups',
        lambda: calls.append(('prune', None)) or 1,
    )
    monkeypatch.setattr(
        'backend.services.scheduler.purge_audit_logs',
        lambda **kwargs: calls.append(('audit', kwargs)) or {
            'archived': 5, 'deleted': 5, 'archive_path': 'a.csv.gz',
        },
    )

    result = run_daily_maintenance()

    assert [item[0] for item in calls] == ['purge', 'backup', 'prune', 'audit']
    # 审计归档必须是真正执行（dry_run=False），不能是预览
    assert calls[-1][1] == {'dry_run': False}
    assert result['purged'] == 2
    assert result['backup'] == 'x.zip'
    assert result['pruned'] == 1
    assert result['audited']['deleted'] == 5


def test_daily_maintenance_continues_after_backup_failure(app, monkeypatch):
    """备份失败不影响后续清理，但结果里标记失败。"""
    monkeypatch.setattr(
        'backend.services.scheduler.purge_expired', lambda days: 0
    )
    monkeypatch.setattr(
        'backend.services.scheduler.purge_audit_logs',
        lambda **kwargs: {'archived': 0, 'deleted': 0, 'archive_path': None},
    )

    def boom():
        """模拟备份失败。"""
        raise RuntimeError('disk full')

    monkeypatch.setattr('backend.services.scheduler.create_backup', boom)
    monkeypatch.setattr(
        'backend.services.scheduler.prune_old_backups', lambda: 3
    )

    result = run_daily_maintenance()

    assert result['backup_error'] == 'disk full'
    assert result['pruned'] == 3
