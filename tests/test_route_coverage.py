"""Task6 路由级覆盖：5 个此前只有服务层测试的接口（P11-009）。"""

import pytest

from backend.services.nodes import soft_delete_subtree
from tests.helpers import create_node as build_node, grant


def _submit(client, headers, node_id, reason='想看看'):
    """提交一条访问申请。"""
    return client.post(
        f'/api/nodes/{node_id}/access-requests',
        json={'reason': reason},
        headers=headers,
    )


def test_logout_invalidates_token(client, login, make_user):
    """登出后旧 token 立即失效（单点登录标识被清空）。"""
    user = make_user('alice')
    headers = login(user)

    assert client.get('/api/auth/me', headers=headers).status_code == 200
    logout = client.post('/api/auth/logout', headers=headers)
    assert logout.status_code == 200
    assert logout.get_json()['message'] == '登出成功'

    again = client.get('/api/auth/me', headers=headers)
    assert again.status_code == 401


def test_logout_requires_token(client):
    """未登录调用登出返回 401。"""
    assert client.post('/api/auth/logout').status_code == 401


def test_my_requests_returns_only_own(client, login, make_user, db_session):
    """`/access-requests/mine` 只返回自己的申请并带节点名。"""
    alice = make_user('alice')
    bob = make_user('bob')
    node = build_node(db_session, '待申请分类')
    db_session.commit()

    created = _submit(client, login(alice), node.id)
    assert created.status_code == 201

    mine = client.get('/api/access-requests/mine', headers=login(alice))
    assert mine.status_code == 200
    items = mine.get_json()['requests']
    assert len(items) == 1
    assert items[0]['node_name'] == '待申请分类'

    others = client.get('/api/access-requests/mine', headers=login(bob))
    assert others.status_code == 200
    assert others.get_json()['requests'] == []


def test_pending_requests_admin_only(client, login, make_user, db_session):
    """`/admin/access-requests` 普通用户 403，管理员 200。"""
    admin = make_user('admin', role='admin')
    alice = make_user('alice')
    node = build_node(db_session, '分类')
    db_session.commit()
    _submit(client, login(alice), node.id)

    denied = client.get('/api/admin/access-requests', headers=login(alice))
    assert denied.status_code == 403

    allowed = client.get('/api/admin/access-requests', headers=login(admin))
    assert allowed.status_code == 200
    assert allowed.get_json()['total'] >= 1


def test_review_requires_approve_field(client, login, make_user, db_session):
    """review 缺 `approve` 字段返回 400。"""
    admin = make_user('admin', role='admin')
    alice = make_user('alice')
    node = build_node(db_session, '分类')
    db_session.commit()
    request_id = _submit(client, login(alice), node.id).get_json()['request']['id']

    response = client.post(
        f'/api/admin/access-requests/{request_id}/review',
        json={},
        headers=login(admin),
    )

    assert response.status_code == 400
    assert 'approve' in response.get_json()['error']


def test_review_by_outsider_returns_403(client, login, make_user, db_session):
    """无 manage 权限的用户 review 返回 403（不泄露申请存在性）。"""
    admin = make_user('admin', role='admin')
    alice = make_user('alice')
    outsider = make_user('outsider')
    node = build_node(db_session, '分类')
    grant(db_session, node, outsider.id, 'view')
    db_session.commit()
    request_id = _submit(client, login(alice), node.id).get_json()['request']['id']

    response = client.post(
        f'/api/admin/access-requests/{request_id}/review',
        json={'approve': True},
        headers=login(outsider),
    )

    assert response.status_code == 403
    del admin


def test_review_twice_returns_409(client, login, make_user, db_session):
    """重复审批同一申请返回 409。"""
    admin = make_user('admin', role='admin')
    alice = make_user('alice')
    node = build_node(db_session, '分类')
    db_session.commit()
    request_id = _submit(client, login(alice), node.id).get_json()['request']['id']
    headers = login(admin)

    first = client.post(
        f'/api/admin/access-requests/{request_id}/review',
        json={'approve': True}, headers=headers,
    )
    assert first.status_code == 200

    second = client.post(
        f'/api/admin/access-requests/{request_id}/review',
        json={'approve': True}, headers=headers,
    )
    assert second.status_code == 409


def test_notifications_read_all_marks_everything(client, login, make_user,
                                                 db_session):
    """`/notifications/read-all` 返回更新条数，且未读数归零。"""
    from backend.models.notification import Notification

    alice = make_user('alice')
    for index in range(3):
        db_session.add(Notification(
            user_id=alice.id,
            type='access_approved',
            title=f'通知{index}',
            content='内容',
            is_read=False,
        ))
    db_session.commit()
    headers = login(alice)

    before = client.get('/api/notifications', headers=headers)
    assert before.status_code == 200
    assert before.get_json()['unread'] == 3

    read_all = client.post('/api/notifications/read-all', headers=headers)
    assert read_all.status_code == 200
    assert read_all.get_json()['updated'] == 3

    after = client.get('/api/notifications', headers=headers)
    assert after.get_json()['unread'] == 0


def test_notifications_read_all_is_idempotent(client, login, make_user,
                                             db_session):
    """没有未读时再次调用返回 0，不报错。"""
    alice = make_user('alice')
    headers = login(alice)

    response = client.post('/api/notifications/read-all', headers=headers)

    assert response.status_code == 200
    assert response.get_json()['updated'] == 0


def test_recycle_restore_endpoint_returns_404_for_hidden_batch(
        client, login, make_user, db_session):
    """接口层同样按 Task4 语义返回 404（保密批次）。"""
    admin = make_user('admin', role='admin')
    outsider = make_user('outsider')
    root = build_node(db_session, '保密根', is_confidential=True)
    batch_id, _ = soft_delete_subtree(admin, root)
    db_session.commit()

    response = client.post(
        f'/api/recycle-bin/{batch_id}/restore', headers=login(outsider)
    )

    assert response.status_code == 404


def test_every_api_route_has_test_reference():
    """静态扫描：每个 API 路由都必须被测试源码引用（no_test_reference = 0）。"""
    from tests.tools.route_coverage import scan

    results = scan()
    unreferenced = [item['path'] for item in results if not item['referenced']]

    assert results, '未扫描到任何 API 路由，检查 create_app 是否正常'
    assert unreferenced == [], f'零测试引用路由：{unreferenced}'
