"""强制改密：未改密前只能访问认证白名单。"""

from tests.conftest import TEST_PASSWORD

NEW_PASSWORD = 'NewPass#2026'


def test_must_change_password_blocks_content(client, login, make_user):
    """未改密用户访问节点树返回 403 与专用 code。"""
    user = make_user('newbie', must_change_password=True)
    headers = login(user)

    response = client.get('/api/nodes/tree', headers=headers)

    assert response.status_code == 403
    assert response.get_json()['code'] == 'password_change_required'


def test_allowlisted_auth_endpoints_still_work(client, login, make_user):
    """未改密用户仍可登录、查看本人信息与健康检查。"""
    user = make_user('newbie', must_change_password=True)
    headers = login(user)

    me = client.get('/api/auth/me', headers=headers)
    assert me.status_code == 200
    assert me.get_json()['user']['must_change_password'] is True
    health = client.get('/api/auth/health')
    assert health.status_code == 200
    assert health.get_json()['status'] == 'healthy'


def test_unauthenticated_request_stays_401(client):
    """未登录访问业务接口仍是 401，而不是强制改密 403。"""
    response = client.get('/api/nodes/tree')

    assert response.status_code == 401
    assert '未登录' in response.get_json()['error']


def test_change_password_unblocks_content(client, login, make_user):
    """改密后恢复业务访问，并清除强制改密标记。"""
    user = make_user('newbie', must_change_password=True)
    headers = login(user)

    changed = client.post('/api/auth/change-password', json={
        'old_password': TEST_PASSWORD,
        'new_password': NEW_PASSWORD,
    }, headers=headers)

    assert changed.status_code == 200, changed.get_json()
    me = client.get('/api/auth/me', headers=headers)
    assert me.get_json()['user']['must_change_password'] is False
    assert client.get('/api/nodes/tree', headers=headers).status_code == 200
