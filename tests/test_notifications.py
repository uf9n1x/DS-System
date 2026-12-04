"""通知写入、未读数、已读标记与触发场景测试。"""

import pytest

from backend.errors import ApiError
from backend.extensions import db
from backend.models.notification import Notification
from backend.services.access_requests import review_request, submit_request
from backend.services.notifications import (
    list_notifications,
    mark_all_read,
    mark_read,
    notify,
    notify_many,
)
from tests.helpers import create_node, grant


def test_notify_creates_unread(db_session, make_user):
    """通知默认未读，带标题与内容。"""
    user = make_user('bob')

    item = notify(user.id, 'permission', '获得新权限', '你可以查看“项目”', '/nodes/1')
    db_session.commit()

    assert item.is_read is False
    assert item.type == 'permission'
    assert item.link == '/nodes/1'


def test_notify_many_deduplicates(db_session, make_user):
    """批量通知对重复用户只写一条。"""
    first = make_user('alice')
    second = make_user('bob')

    count = notify_many([first.id, second.id, first.id], 'permission', 'T', 'C')

    assert count == 2


def test_list_notifications_returns_unread_count(db_session, make_user):
    """列表同时返回未读数，并支持只看未读。"""
    user = make_user('bob')
    notify(user.id, 'permission', 'A', 'a')
    second = notify(user.id, 'permission', 'B', 'b')
    db_session.flush()
    mark_read(user, second.id)
    db_session.commit()

    items, total, unread = list_notifications(user)
    assert total == 2
    assert unread == 1

    only_unread, only_total, _ = list_notifications(user, unread_only=True)
    assert only_total == 1
    assert only_unread[0].title == 'A'


def test_mark_read_rejects_other_users_notification(db_session, make_user):
    """不能标记他人的通知。"""
    owner = make_user('alice')
    other = make_user('bob')
    item = notify(owner.id, 'permission', 'A', 'a')
    db_session.flush()

    with pytest.raises(ApiError) as exc:
        mark_read(other, item.id)
    assert exc.value.status_code == 404
    assert '通知不存在' in exc.value.message


def test_access_review_notification_links_to_category(
    db_session, make_user
):
    """审批通知的跳转地址必须能被前端路由识别。"""
    admin = make_user('admin', role='admin')
    applicant = make_user('bob')
    node = create_node(db_session, '受保护项目')
    request = submit_request(applicant, node.id, '需要查阅')
    db_session.flush()

    review_request(admin, request.id, True)
    db_session.flush()

    item = (
        Notification.query.filter_by(user_id=applicant.id)
        .order_by(Notification.id.desc())
        .first()
    )
    assert item.link == f'/category/{node.id}'


def test_mark_all_read(db_session, make_user):
    """一键已读返回更新条数。"""
    user = make_user('bob')
    notify(user.id, 'permission', 'A', 'a')
    notify(user.id, 'permission', 'B', 'b')
    db_session.commit()

    assert mark_all_read(user) == 2
    _, _, unread = list_notifications(user)
    assert unread == 0


def test_approval_notifies_applicant(db_session, make_user):
    """审批结果通知申请人。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    node = create_node(db_session, '项目')
    request = submit_request(user, node.id, '申请')
    db_session.commit()

    review_request(admin, request.id, True, '同意')
    db_session.commit()

    items = Notification.query.filter_by(user_id=user.id).all()
    assert any('批准' in item.title for item in items)


def test_grant_notifies_principal(client, login, make_user, db_session):
    """新增授权时通知被授权用户。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    headers = login(admin)
    node = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': '项目',
    }, headers=headers).get_json()['node']

    client.post(f"/api/nodes/{node['id']}/acl", json={
        'principal_type': 'user', 'principal_id': user.id, 'permission': 'view',
    }, headers=headers)

    db_session.expire_all()
    items = Notification.query.filter_by(user_id=user.id).all()
    assert any('权限' in item.title for item in items)


def test_notifications_api(client, login, make_user, db_session):
    """接口返回列表、未读数并可标记已读。"""
    user = make_user('bob')
    item = notify(user.id, 'permission', 'A', 'a')
    db_session.flush()
    headers = login(user)

    listed = client.get('/api/notifications', headers=headers)
    assert listed.status_code == 200
    assert listed.get_json()['unread'] >= 1

    marked = client.post(f"/api/notifications/{item.id}/read", headers=headers)
    assert marked.status_code == 200
    assert marked.get_json()['notification']['is_read'] is True


def test_notifications_invalid_page_returns_400(client, login, make_user):
    """非法 page 返回 400，而不是 500。"""
    user = make_user('bob')
    headers = login(user)

    response = client.get('/api/notifications?page=abc', headers=headers)

    assert response.status_code == 400
    assert 'page' in response.get_json()['error']
