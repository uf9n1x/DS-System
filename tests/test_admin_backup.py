"""管理员立即备份接口测试。"""

import os

from backend.models.audit import AuditLog


def test_admin_can_trigger_backup(client, login, make_user, monkeypatch, tmp_path):
    """管理员触发备份，返回文件名与大小并写审计。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    target = tmp_path / 'ds_backup_20261203_100000.zip'
    target.write_bytes(b'zip')
    monkeypatch.setattr(
        'backend.routes.admin_backup.create_backup',
        lambda: str(target),
    )
    monkeypatch.setattr(
        'backend.routes.admin_backup.prune_old_backups',
        lambda: 0,
    )

    response = client.post('/api/admin/backup', headers=headers)

    assert response.status_code == 201, response.get_json()
    payload = response.get_json()['backup']
    assert payload['name'] == os.path.basename(target)
    assert payload['size'] == 3
    log = AuditLog.query.filter_by(action='backup.create').one()
    assert log.target_name == os.path.basename(target)


def test_admin_lists_backups(client, login, make_user, monkeypatch):
    """管理员可查看备份列表。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    monkeypatch.setattr(
        'backend.routes.admin_backup.list_backups',
        lambda: [{'name': 'a.zip', 'size': 1, 'created_at': '2026-12-03T10:00:00'}],
    )

    response = client.get('/api/admin/backup', headers=headers)

    assert response.status_code == 200
    assert response.get_json()['backups'][0]['name'] == 'a.zip'


def test_normal_user_cannot_trigger_backup(client, login, make_user):
    """普通用户不能触发或查看备份。"""
    user = make_user('bob')
    headers = login(user)

    denied_create = client.post('/api/admin/backup', headers=headers)
    denied_list = client.get('/api/admin/backup', headers=headers)
    assert denied_create.status_code == 403
    assert '管理员' in denied_create.get_json()['error']
    assert denied_list.status_code == 403
    assert '管理员' in denied_list.get_json()['error']
