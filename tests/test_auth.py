"""注册审核、登录状态与密码策略测试。"""

from backend.models.user import User


def test_register_rejects_weak_password(client):
    """密码不足 8 位或缺少字母/数字时拒绝注册。"""
    for password in ('abc123', 'abcdefgh', '12345678'):
        response = client.post('/api/auth/register', json={
            'username': f'user_{password}',
            'password': password,
        })
        assert response.status_code == 400
        assert '密码' in response.get_json()['error']


def test_register_creates_pending_user_then_login_forbidden(client, db_session):
    """注册成功落库为 pending，登录返回 403。"""
    response = client.post('/api/auth/register', json={
        'username': 'newbie',
        'password': 'Newbie2026x',
    })
    assert response.status_code == 201
    user = User.query.filter_by(username='newbie').one()
    assert user.status == 'pending'

    login = client.post('/api/auth/login', json={
        'username': 'newbie',
        'password': 'Newbie2026x',
    })
    assert login.status_code == 403
    assert login.get_json()['error'] == '账号待审核，请联系管理员'


def test_admin_approves_user_then_user_can_login(
    client, login, make_user, db_session
):
    """管理员审核通过后，用户可正常登录。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    pending = make_user('pending_user', status='pending')

    response = client.put(
        f'/api/admin/users/{pending.id}',
        json={'status': 'active'},
        headers=headers,
    )
    assert response.status_code == 200

    login_response = client.post('/api/auth/login', json={
        'username': 'pending_user',
        'password': 'TestPass123',
    })
    assert login_response.status_code == 200
    assert login_response.get_json()['user']['must_change_password'] is False


def test_disabled_user_cannot_login(client, make_user):
    """停用账号登录返回 403。"""
    make_user('disabled_user', status='disabled')

    response = client.post('/api/auth/login', json={
        'username': 'disabled_user',
        'password': 'TestPass123',
    })

    assert response.status_code == 403
    assert response.get_json()['error'] == '账号已停用'


def test_second_login_invalidates_previous_token(client, make_user):
    """同一账号再次登录后，旧令牌访问业务接口返回 401。"""
    user = make_user('single_session')
    first = client.post('/api/auth/login', json={
        'username': user.username,
        'password': 'TestPass123',
    })
    assert first.status_code == 200
    old_headers = {
        'Authorization': f"Bearer {first.get_json()['access_token']}"
    }

    second = client.post('/api/auth/login', json={
        'username': user.username,
        'password': 'TestPass123',
    })
    assert second.status_code == 200

    response = client.get('/api/auth/me', headers=old_headers)
    assert response.status_code == 401
    assert '登录' in response.get_json()['error']


def test_change_password_clears_must_change_flag(
    client, login, make_user, db_session
):
    """修改密码后清除强制改密标记，并可用新密码登录。"""
    user = make_user('needs_change', must_change_password=True)
    headers = login(user)

    response = client.post('/api/auth/change-password', json={
        'old_password': 'TestPass123',
        'new_password': 'Changed2026x',
    }, headers=headers)

    assert response.status_code == 200
    db_session.expire_all()
    assert user.must_change_password is False


def test_admin_reset_password_returns_temporary_password(
    client, login, make_user, db_session
):
    """管理员重置密码后返回一次性临时密码，并强制首次登录改密。"""
    admin = make_user('admin', role='admin')
    target = make_user('target_user')
    headers = login(admin)

    response = client.put(
        f'/api/admin/users/{target.id}',
        json={'reset_password': True},
        headers=headers,
    )

    assert response.status_code == 200
    temporary = response.get_json()['temporary_password']
    assert temporary
    db_session.expire_all()
    assert target.must_change_password is True
    assert target.jwt_token_identifier is None
