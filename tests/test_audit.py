"""审计日志写入与查询接口测试。"""

from backend.models.audit import AuditLog
from backend.services.audit import record_audit


def test_record_audit_persists_actor_and_ip(app, db_session, make_user):
    """审计写入应记录操作人、动作、对象与 IP。"""
    user = make_user('auditor', role='admin')

    with app.test_request_context('/api/nodes', headers={'X-Forwarded-For': '10.0.0.8'}):
        record_audit(
            'node.create',
            target_type='node',
            target_id=1,
            target_name='重点人库',
            detail={'parent_id': None},
            user=user,
        )
        db_session.commit()

    log = AuditLog.query.one()
    assert log.user_id == user.id
    assert log.username == 'auditor'
    assert log.action == 'node.create'
    assert log.ip == '10.0.0.8'
    assert log.detail == {'parent_id': None}


def test_audit_logs_requires_admin(client, login, make_user):
    """普通用户不能查看审计日志。"""
    user = make_user('bob')
    headers = login(user)

    response = client.get('/api/admin/audit-logs', headers=headers)

    assert response.status_code == 403
    assert '管理员' in response.get_json()['error']


def test_audit_logs_filters_by_action(client, login, make_user, db_session):
    """审计查询支持按动作过滤并分页返回。"""
    admin = make_user('admin', role='admin')
    db_session.add_all([
        AuditLog(action='node.create', target_type='node', target_name='A'),
        AuditLog(action='node.delete', target_type='node', target_name='A'),
    ])
    db_session.flush()
    headers = login(admin)

    response = client.get(
        '/api/admin/audit-logs?action=node.create',
        headers=headers,
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload['total'] == 1
    assert payload['items'][0]['action'] == 'node.create'


def test_audit_invalid_page_returns_400(client, login, make_user):
    """审计日志非法 page 返回 400。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)

    response = client.get(
        '/api/admin/audit-logs?page=abc', headers=headers
    )

    assert response.status_code == 400
    assert 'page' in response.get_json()['error']
