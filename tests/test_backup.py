"""备份：文件名、保留策略、zip 结构与失败处理测试。"""

import os
import zipfile
from datetime import datetime, timedelta

import pytest

from backend.errors import ApiError
from backend.services.backup import (
    backup_filename,
    create_backup,
    prune_old_backups,
)


def test_backup_filename_format():
    """备份文件名含日期时间。"""
    name = backup_filename(datetime(2026, 12, 3, 9, 30, 15))
    assert name == 'ds_backup_20261203_093015.zip'


def test_prune_removes_only_expired(tmp_path, monkeypatch, app):
    """只清理超过 30 天的备份文件。"""
    monkeypatch.setitem(app.config, 'BACKUP_FOLDER', str(tmp_path))
    old = tmp_path / 'ds_backup_20200101_000000.zip'
    fresh = tmp_path / 'ds_backup_20261201_000000.zip'
    old.write_bytes(b'old')
    fresh.write_bytes(b'new')
    old_time = (datetime.now() - timedelta(days=40)).timestamp()
    os.utime(old, (old_time, old_time))

    with app.app_context():
        removed = prune_old_backups(keep_days=30)

    assert removed == 1
    assert not old.exists()
    assert fresh.exists()


def test_create_backup_packages_sql_and_uploads(tmp_path, monkeypatch, app):
    """备份 zip 内含两个库的 SQL 与 uploads 目录。"""
    monkeypatch.setitem(app.config, 'BACKUP_FOLDER', str(tmp_path))
    monkeypatch.setattr(
        'backend.services.backup.dump_database',
        lambda config, target: target.write_text('-- dump', encoding='utf-8'),
    )
    # 上传目录必须是运行时配置的那个：先放一个文件，断言 zip 里有 uploads/。
    uploads = tmp_path / 'uploads'
    uploads.mkdir()
    (uploads / 'probe.txt').write_text('x', encoding='utf-8')
    monkeypatch.setitem(app.config, 'UPLOAD_FOLDER', str(uploads))

    with app.app_context():
        path = create_backup()

    assert os.path.exists(path)
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
    assert 'ds_system.sql' in names
    assert 'ds_data.sql' in names
    assert any(name.startswith('uploads/') for name in names)


def test_create_backup_cleans_partial_file_on_failure(tmp_path, monkeypatch, app):
    """mysqldump 失败时不留半成品 zip。"""
    monkeypatch.setitem(app.config, 'BACKUP_FOLDER', str(tmp_path))

    def boom(config, target):
        """模拟 mysqldump 失败。"""
        raise RuntimeError('mysqldump failed')

    monkeypatch.setattr('backend.services.backup.dump_database', boom)

    with app.app_context(), pytest.raises(ApiError) as exc:
        create_backup()
    assert exc.value.status_code == 500
    assert not list(tmp_path.glob('*.zip'))


def test_dump_database_rejects_missing_mysqldump(monkeypatch, tmp_path):
    """找不到 mysqldump 时给出明确错误。"""
    from backend.services.backup import dump_database

    monkeypatch.setattr('backend.services.backup.MYSQLDUMP', 'not-exist.exe')
    with pytest.raises(ApiError) as exc:
        dump_database(
            {'user': 'root', 'password': 'x', 'host': '127.0.0.1',
             'port': 3306, 'database': 'ds_system'},
            tmp_path / 'a.sql',
        )
    assert exc.value.status_code == 500
    assert 'mysqldump' in exc.value.message
