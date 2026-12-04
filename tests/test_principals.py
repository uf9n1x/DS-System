"""Task7 `/acl/principals` 收敛：只返回 active 且排除自己，支持 q 与分页（P11-012 / D-3）。"""

from tests.helpers import create_node as build_node, grant


def _node(db_session):
    """建一个节点，返回节点对象。"""
    node = build_node(db_session, '授权目标')
    db_session.commit()
    return node


def test_principals_excludes_self_and_inactive(client, login, make_user,
                                               db_session):
    """只返回 active 用户，且不含调用者自己。"""
    manager = make_user('manager')
    active = make_user('active_one')
    make_user('pending_one', status='pending')
    make_user('disabled_one', status='disabled')
    node = _node(db_session)
    grant(db_session, node, manager.id, 'manage')
    db_session.commit()

    response = client.get(f'/api/nodes/{node.id}/acl/principals',
                          headers=login(manager))

    assert response.status_code == 200
    payload = response.get_json()
    names = [item['name'] for item in payload['users']]
    assert 'active_one' in names
    assert 'pending_one' not in names
    assert 'disabled_one' not in names
    assert 'manager' not in names          # 排除自己
    assert payload['total'] == len(payload['users'])
    assert payload['page'] == 1
    assert payload['page_size'] == 20
    del active


def test_principals_supports_keyword_search(client, login, make_user,
                                            db_session):
    """`q` 按用户名模糊匹配（大小写不敏感）。"""
    manager = make_user('manager')
    make_user('zhangsan')
    make_user('zhangwei')
    make_user('lisi')
    node = _node(db_session)
    grant(db_session, node, manager.id, 'manage')
    db_session.commit()

    response = client.get(
        f'/api/nodes/{node.id}/acl/principals?q=ZHANG',
        headers=login(manager),
    )

    assert response.status_code == 200
    names = sorted(item['name'] for item in response.get_json()['users'])
    assert names == ['zhangsan', 'zhangwei']


def test_principals_paginates(client, login, make_user, db_session):
    """分页字段齐全，第二页返回剩余项。"""
    manager = make_user('manager')
    for index in range(5):
        make_user(f'user{index}')
    node = _node(db_session)
    grant(db_session, node, manager.id, 'manage')
    db_session.commit()

    first = client.get(
        f'/api/nodes/{node.id}/acl/principals?page=1&page_size=2',
        headers=login(manager),
    )
    second = client.get(
        f'/api/nodes/{node.id}/acl/principals?page=2&page_size=2',
        headers=login(manager),
    )

    assert first.status_code == 200
    assert len(first.get_json()['users']) == 2
    assert first.get_json()['total'] == 5
    assert second.status_code == 200
    assert len(second.get_json()['users']) == 2
    assert {item['id'] for item in first.get_json()['users']} & {
        item['id'] for item in second.get_json()['users']
    } == set()


def test_principals_rejects_oversized_page_size(client, login, make_user,
                                               db_session):
    """page_size 超上限返回 400（与 Task4 口径一致）。"""
    manager = make_user('manager')
    node = _node(db_session)
    grant(db_session, node, manager.id, 'manage')
    db_session.commit()

    response = client.get(
        f'/api/nodes/{node.id}/acl/principals?page_size=101',
        headers=login(manager),
    )

    assert response.status_code == 400
    assert 'page_size' in response.get_json()['error']


def test_grant_rejects_pending_user(client, login, make_user, db_session):
    """给 pending 用户授权返回 400（D-3 定稿）。"""
    manager = make_user('manager')
    pending = make_user('waiting', status='pending')
    node = _node(db_session)
    grant(db_session, node, manager.id, 'manage')
    db_session.commit()

    response = client.post(
        f'/api/nodes/{node.id}/acl',
        json={
            'principal_type': 'user',
            'principal_id': pending.id,
            'permission': 'view',
        },
        headers=login(manager),
    )

    assert response.status_code == 400
    assert '尚未启用' in response.get_json()['error']


def test_grant_rejects_disabled_user(client, login, make_user, db_session):
    """给 disabled 用户授权返回 400。"""
    manager = make_user('manager')
    disabled = make_user('gone', status='disabled')
    node = _node(db_session)
    grant(db_session, node, manager.id, 'manage')
    db_session.commit()

    response = client.post(
        f'/api/nodes/{node.id}/acl',
        json={
            'principal_type': 'user',
            'principal_id': disabled.id,
            'permission': 'view',
        },
        headers=login(manager),
    )

    assert response.status_code == 400
    assert '尚未启用' in response.get_json()['error']


def test_grant_still_accepts_active_user(client, login, make_user, db_session):
    """active 用户仍可正常授权。"""
    manager = make_user('manager')
    target = make_user('target')
    node = _node(db_session)
    grant(db_session, node, manager.id, 'manage')
    db_session.commit()

    response = client.post(
        f'/api/nodes/{node.id}/acl',
        json={
            'principal_type': 'user',
            'principal_id': target.id,
            'permission': 'view',
        },
        headers=login(manager),
    )

    assert response.status_code == 201
    assert response.get_json()['message'] == '授权成功'
    # 回读确认授权真的落库
    listed = client.get(f'/api/nodes/{node.id}/acl', headers=login(manager))
    entries = listed.get_json()['acl']
    assert any(
        item['principal_id'] == target.id and item['permission'] == 'view'
        for item in entries
    )


def test_grant_principals_service_signature():
    """服务层函数必须接受 q/page/page_size 参数（防止路由与实现脱节）。"""
    import inspect

    from backend.services.acl_view import grant_principals

    signature = inspect.signature(grant_principals)
    for name in ('q', 'page', 'page_size'):
        assert name in signature.parameters, f'缺少参数 {name}' 


def test_acl_panel_frontend_uses_search_params():
    """前端授权面板必须传 q/page/page_size，防止退回"一次拉全库用户"。"""
    import os

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, 'frontend', 'src', 'components', 'AclPanel.vue')
    with open(path, encoding='utf-8') as handle:
        text = handle.read()

    assert 'aclPrincipals(props.nodeId, params)' in text
    assert 'page_size: 20' in text
    assert 'params.q' in text
    assert '继续输入以搜索' in text
