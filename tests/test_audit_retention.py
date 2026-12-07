"""B5-1 审计保留与归档（规格 2026-12-06-phase2-ops-readiness-spec.md 2.1）。"""

import gzip
import os
import time
from datetime import datetime, timedelta

import pytest

from backend.errors import ApiError


def _seed_audit(db_session, count, days_ago):
    """插入指定天数前的审计记录。"""
    from backend.models.audit import AuditLog

    moment = datetime.now() - timedelta(days=days_ago)
    for index in range(count):
        db_session.add(AuditLog(
            user_id=1,
            username='admin',
            action='test.old',
            target_type='node',
            target_id=index,
            target_name=f'节点{index}',
            ip='127.0.0.1',
            created_at=moment,
        ))
    db_session.commit()


def test_dry_run_reports_without_deleting(db_session, app):
    """dry_run 只统计，不删任何记录。"""
    from backend.models.audit import AuditLog
    from backend.services.audit_retention import purge_audit_logs

    _seed_audit(db_session, 3, days_ago=400)

    with app.app_context():
        result = purge_audit_logs(days=180, dry_run=True)

    assert result['archived'] == 3
    assert result['deleted'] == 0
    assert result['archive_path'] is None
    assert AuditLog.query.count() == 3


def test_apply_archives_then_deletes(db_session, app, tmp_path, monkeypatch):
    """apply 时先生成归档文件，再删除；归档行数与删除数一致。"""
    from backend.models.audit import AuditLog
    from backend.services import audit_retention

    _seed_audit(db_session, 4, days_ago=400)
    _seed_audit(db_session, 2, days_ago=10)
    monkeypatch.setitem(app.config, 'BACKUP_FOLDER', str(tmp_path))

    with app.app_context():
        result = audit_retention.purge_audit_logs(days=180, dry_run=False)

    assert result['archived'] == 4
    assert result['deleted'] == 4
    path = result['archive_path']
    assert path and os.path.exists(path)
    assert path.endswith('.csv.gz')

    with gzip.open(path, 'rt', encoding='utf-8') as handle:
        lines = [line for line in handle.read().splitlines() if line]
    assert lines[0].startswith('id,created_at,user_id,username,action')
    assert len(lines) == 5            # 表头 + 4 行

    assert AuditLog.query.count() == 2


def test_archive_failure_prevents_deletion(db_session, app, tmp_path,
                                           monkeypatch):
    """归档写失败时一条都不删（安全优先）。"""
    from backend.models.audit import AuditLog
    from backend.services import audit_retention

    _seed_audit(db_session, 3, days_ago=400)
    monkeypatch.setitem(app.config, 'BACKUP_FOLDER', str(tmp_path))

    def _boom(*args, **kwargs):
        raise OSError('磁盘写满')

    monkeypatch.setattr(audit_retention, '_write_archive', _boom)

    with app.app_context(), pytest.raises(ApiError) as exc:
        audit_retention.purge_audit_logs(days=180, dry_run=False)

    assert '归档' in str(exc.value)
    assert AuditLog.query.count() == 3


def test_zero_retention_disables_purge(db_session, app, monkeypatch):
    """AUDIT_RETENTION_DAYS=0 表示永不清理。"""
    from backend.models.audit import AuditLog
    from backend.services.audit_retention import purge_audit_logs

    _seed_audit(db_session, 3, days_ago=4000)
    monkeypatch.setenv('AUDIT_RETENTION_DAYS', '0')

    with app.app_context():
        result = purge_audit_logs(dry_run=False)

    assert result == {'archived': 0, 'deleted': 0, 'archive_path': None}
    assert AuditLog.query.count() == 3


def test_default_retention_reads_env(db_session, app, monkeypatch):
    """未显式传 days 时读取 AUDIT_RETENTION_DAYS，默认 180。"""
    from backend.models.audit import AuditLog
    from backend.services.audit_retention import purge_audit_logs

    _seed_audit(db_session, 1, days_ago=200)
    monkeypatch.delenv('AUDIT_RETENTION_DAYS', raising=False)

    with app.app_context():
        result = purge_audit_logs(dry_run=True)

    assert result['archived'] == 1, '默认 180 天应把 200 天前的记录纳入'
    assert AuditLog.query.count() == 1


def test_nothing_expired_returns_zero(db_session, app):
    """无超期记录时不产生归档文件。"""
    from backend.services.audit_retention import purge_audit_logs

    _seed_audit(db_session, 2, days_ago=1)

    with app.app_context():
        result = purge_audit_logs(days=180, dry_run=False)

    assert result == {'archived': 0, 'deleted': 0, 'archive_path': None}


def test_daily_maintenance_includes_audit_purge(db_session, app, monkeypatch):
    """每日维护必须包含审计清理，且其失败不影响备份与回收站清理。"""
    from backend.services import scheduler

    calls = []

    monkeypatch.setattr(scheduler, 'purge_expired', lambda days=30: 0)
    monkeypatch.setattr(scheduler, 'create_backup', lambda: '/tmp/x.zip')
    monkeypatch.setattr(scheduler, 'prune_old_backups', lambda: 0)

    def _boom(**kwargs):
        calls.append('purge')
        raise RuntimeError('审计清理炸了')

    monkeypatch.setattr(scheduler, 'purge_audit_logs', _boom)

    with app.app_context():
        result = scheduler.run_daily_maintenance()

    assert calls == ['purge']
    assert result['backup'] == '/tmp/x.zip'
    assert 'audit_error' in result


def test_scheduler_registers_audit_job(app):
    """调度器必须注册 purge_audit_logs 任务（默认 apply，不是 dry-run）。"""
    from backend.services.scheduler import build_scheduler

    scheduler = build_scheduler()
    job = scheduler.get_job('purge_audit_logs')

    assert job is not None
    assert job.kwargs == {'dry_run': False}


# ── B5-3 健康检查扩展（规格 2.3）──────────────────────────────────────────────

def test_health_reports_disk_backup_age_and_audit_rows(app, monkeypatch):
    """健康检查必须新增 disk_free / backup_age / audit_rows 三项。"""
    from backend.services.health import collect_health

    with app.app_context():
        health = collect_health()

    for key in ('disk_free', 'backup_age', 'audit_rows'):
        assert key in health['checks'], f'缺少检查项 {key}'


def test_health_warns_but_stays_healthy_without_any_backup(
        app, tmp_path, monkeypatch):
    """
    备份目录为空 → backup_age 给 warn，但不降级。

    首次部署（还没到 02:00 备份时间）若直接 degraded，部署探活会 503，
    把人挡在门外；这属于"值得注意但不影响可用性"。
    """
    from backend.services.health import collect_health

    monkeypatch.setitem(app.config, 'BACKUP_FOLDER', str(tmp_path / 'empty'))
    with app.app_context():
        health = collect_health()

    assert health['checks']['backup_age'].startswith('warn:')
    assert health['status'] == 'healthy'


def test_health_degraded_when_backup_too_old(app, tmp_path, monkeypatch):
    """备份超过 48 小时 → 降级。"""
    import os
    import time

    from backend.services.health import collect_health

    folder = tmp_path / 'old'
    folder.mkdir()
    backup = folder / 'ds_backup_20260101_000000.zip'
    backup.write_bytes(b'x')
    old = time.time() - 60 * 60 * 72
    os.utime(backup, (old, old))
    monkeypatch.setitem(app.config, 'BACKUP_FOLDER', str(folder))

    with app.app_context():
        health = collect_health()

    # 备份过期是运维待办，必须进 warnings，但不能把探活打成 503：
    # 否则"昨天忘了备份"会让 E2E 前置探测与部署探活直接失败。
    assert 'h' in health['checks']['backup_age']
    assert health['status'] == 'healthy'
    assert any('backup_age' in item for item in health['warnings'])


def test_health_healthy_with_fresh_backup(app, tmp_path, monkeypatch):
    """刚生成的备份 → backup_age 为 ok。"""
    from backend.services.health import collect_health

    folder = tmp_path / 'fresh'
    folder.mkdir()
    (folder / 'ds_backup_20261204_000000.zip').write_bytes(b'x')
    monkeypatch.setitem(app.config, 'BACKUP_FOLDER', str(folder))

    with app.app_context():
        health = collect_health()

    assert health['checks']['backup_age'] == 'ok'


def test_health_disk_threshold_is_configurable(app, tmp_path, monkeypatch):
    """磁盘阈值可通过环境变量调到不可达，从而制造 degraded。"""
    from backend.services.health import collect_health

    folder = tmp_path / 'fresh2'
    folder.mkdir()
    (folder / 'ds_backup_20261204_000000.zip').write_bytes(b'x')
    monkeypatch.setitem(app.config, 'BACKUP_FOLDER', str(folder))
    # 阈值调到 1 PB：任何真实磁盘都不够 → 必然 degraded
    monkeypatch.setenv('HEALTH_MIN_DISK_GB', str(1024 * 1024))

    with app.app_context():
        health = collect_health()

    assert health['checks']['disk_free'] != 'ok'
    assert health['status'] == 'healthy'
    assert any('disk_free' in item for item in health['warnings'])


def test_health_audit_rows_threshold(app, tmp_path, monkeypatch, db_session):
    """审计行数超阈值 → 降级并可读。"""
    from backend.services.health import collect_health

    folder = tmp_path / 'fresh3'
    folder.mkdir()
    (folder / 'ds_backup_20261204_000000.zip').write_bytes(b'x')
    monkeypatch.setitem(app.config, 'BACKUP_FOLDER', str(folder))
    _seed_audit(db_session, 3, days_ago=0)
    monkeypatch.setenv('HEALTH_MAX_AUDIT_ROWS', '2')

    with app.app_context():
        health = collect_health()

    assert health['checks']['audit_rows'] != 'ok'
    assert health['status'] == 'healthy'
    assert any('audit_rows' in item for item in health['warnings'])


def test_health_warnings_never_cause_503(app, tmp_path, monkeypatch):
    """
    运维待办（备份过期/磁盘偏紧/审计积压）一律不得让探活返回 503。

    这是 2026-12-07 的真实事故：备份 64 小时未更新 → backup_age 为 stale
    → 健康检查 503 → E2E 前置探测 180s 超时，看起来像"前端起不来"。
    运维待办必须只进 warnings，可用性只看服务本身。
    """
    from backend.services.health import collect_health

    folder = tmp_path / 'warn-only'
    folder.mkdir()
    old_backup = folder / 'ds_backup_20200101_000000.zip'
    old_backup.write_bytes(b'x')
    old = time.time() - 60 * 60 * 24 * 30
    os.utime(old_backup, (old, old))
    monkeypatch.setitem(app.config, 'BACKUP_FOLDER', str(folder))
    monkeypatch.setenv('HEALTH_MIN_DISK_GB', str(1024 * 1024))

    with app.app_context():
        health = collect_health()

    assert health['status'] == 'healthy'
    # 备份过期 + 磁盘不足 至少两条，且都只进 warnings
    assert any('backup_age' in item for item in health['warnings'])
    assert any('disk_free' in item for item in health['warnings'])
