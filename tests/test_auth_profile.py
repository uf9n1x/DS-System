"""个人页改邮箱接口测试：校验、唯一性与审计。"""

from backend.models.audit import AuditLog
from backend.models.user import User


def _patch_email(client, headers, email):
    """调用改邮箱接口，返回响应对象。"""
    return client.patch('/api/auth/me', json={'email': email}, headers=headers)


def test_update_email_success(client, login, make_user, db_session):
    """修改邮箱成功时返回新邮箱并落库。"""
    user = make_user('alice')
    headers = login(user)

    response = _patch_email(client, headers, 'alice@example.com')

    assert response.status_code == 200
    payload = response.get_json()['user']
    assert payload['email'] == 'alice@example.com'
    assert payload['username'] == 'alice'
    assert payload['created_at']
    db_session.expire_all()
    assert User.query.filter_by(username='alice').one().email == 'alice@example.com'


def test_update_email_empty_clears_value(client, login, make_user, db_session):
    """strip 后为空字符串时把邮箱存为 NULL。"""
    user = make_user('alice')
    user.email = 'old@example.com'
    db_session.flush()
    headers = login(user)

    response = _patch_email(client, headers, '   ')

    assert response.status_code == 200
    assert response.get_json()['user']['email'] is None
    db_session.expire_all()
    assert User.query.filter_by(username='alice').one().email is None


def test_update_email_rejects_invalid_format(client, login, make_user):
    """缺少 @ 或域名点号时返回 400。"""
    user = make_user('alice')
    headers = login(user)

    for email in ('not-an-email', 'a@b', 'a b@example.com', '@example.com'):
        response = _patch_email(client, headers, email)
        assert response.status_code == 400
        assert response.get_json()['error'] == '邮箱格式不正确'


def test_update_email_rejects_too_long(client, login, make_user):
    """邮箱超过 100 个字符时返回 400。"""
    user = make_user('alice')
    headers = login(user)
    email = f"{'a' * 95}@example.com"

    response = _patch_email(client, headers, email)

    assert response.status_code == 400
    assert '100' in response.get_json()['error']


def test_update_email_rejects_duplicate(client, login, make_user, db_session):
    """与他人邮箱重复时返回 400。"""
    alice = make_user('alice')
    bob = make_user('bob')
    bob.email = 'taken@example.com'
    db_session.flush()
    headers = login(alice)

    response = _patch_email(client, headers, 'taken@example.com')

    assert response.status_code == 400
    assert response.get_json()['error'] == '邮箱已存在'


def test_update_email_allows_same_value(client, login, make_user, db_session):
    """改成自己当前邮箱不触发重复校验。"""
    user = make_user('alice')
    user.email = 'alice@example.com'
    db_session.flush()
    headers = login(user)

    response = _patch_email(client, headers, 'alice@example.com')

    assert response.status_code == 200
    assert response.get_json()['user']['email'] == 'alice@example.com'


def test_update_email_writes_audit(client, login, make_user, db_session):
    """改邮箱写审计 auth.update_profile，detail 记录 fields=['email']。"""
    user = make_user('alice')
    headers = login(user)

    response = _patch_email(client, headers, 'alice@example.com')
    assert response.status_code == 200

    log = AuditLog.query.filter_by(action='auth.update_profile').one()
    assert log.target_type == 'user'
    assert log.target_id == user.id
    assert log.target_name == 'alice'
    assert log.detail == {'fields': ['email']}


def test_update_email_requires_login(client):
    """未登录调用改邮箱返回 401。"""
    response = client.patch('/api/auth/me', json={'email': 'a@example.com'})

    assert response.status_code == 401


def test_update_email_rejects_non_string_values(client, login, make_user):
    """email 为数字、数组时返回 400，不能触发 500。"""
    user = make_user('alice')
    headers = login(user)

    for payload in ({'email': 123}, {'email': []}, {'email': {}}):
        response = client.patch('/api/auth/me', json=payload, headers=headers)
        assert response.status_code == 400
        assert response.get_json()['error'] == '邮箱必须是字符串'


def test_update_email_rejects_missing_key(client, login, make_user):
    """缺少 email 键时返回 400。"""
    user = make_user('alice')
    headers = login(user)

    response = client.patch('/api/auth/me', json={}, headers=headers)

    assert response.status_code == 400
    assert 'email' in response.get_json()['error']


def test_update_email_rejects_non_object_body(client, login, make_user):
    """请求体不是 JSON 对象时返回 400。"""
    user = make_user('alice')
    headers = login(user)

    response = client.patch('/api/auth/me', json=[], headers=headers)

    assert response.status_code == 400
    assert response.get_json()['error'] == '请求体必须是对象'


def test_update_email_null_clears_value(client, login, make_user, db_session):
    """显式传 null 也按清空处理。"""
    user = make_user('alice')
    user.email = 'old@example.com'
    db_session.flush()
    headers = login(user)

    response = client.patch(
        '/api/auth/me', json={'email': None}, headers=headers,
    )

    assert response.status_code == 200
    assert response.get_json()['user']['email'] is None
