"""权限矩阵：管理员、普通用户、用户组与受保护节点。"""

from backend.models.node import Node
from backend.models.user_group import UserGroup, UserGroupMember
from tests.helpers import grant


def _category(client, headers, name, parent_id=None, confidential=False):
    """通过接口创建分类并返回节点 JSON。"""
    response = client.post('/api/nodes', json={
        'parent_id': parent_id,
        'node_type': 'category',
        'name': name,
        'is_confidential': confidential,
    }, headers=headers)
    assert response.status_code == 201, response.get_json()
    return response.get_json()['node']


def _table(client, headers, parent_id, name='矩阵表'):
    """通过接口创建资料表并返回元数据。"""
    response = client.post('/api/tables', json={
        'parent_id': parent_id,
        'display_name': name,
        'fields': [{'display_name': '姓名', 'field_type': 'text'}],
    }, headers=headers)
    assert response.status_code == 201, response.get_json()
    return response.get_json()['table']


def _group_with_user(db_session, name, user):
    """创建用户组并把用户加入，返回组对象。"""
    group = UserGroup(name=name)
    db_session.add(group)
    db_session.flush()
    db_session.add(UserGroupMember(group_id=group.id, user_id=user.id))
    db_session.flush()
    return group


def test_admin_manages_confidential_category(client, login, make_user):
    """管理员可以打开受保护分类、子节点与授权面板。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    root = _category(client, headers, '矩阵根')
    protected = _category(
        client, headers, '矩阵受保护', parent_id=root['id'], confidential=True
    )
    child = _category(client, headers, '矩阵子分类', parent_id=protected['id'])

    tree = client.get('/api/nodes/tree', headers=headers)
    root_item = next(
        item for item in tree.get_json()['tree'] if item['id'] == root['id']
    )
    protected_item = next(
        item for item in root_item['children'] if item['id'] == protected['id']
    )
    assert protected_item['permission'] == 'manage'

    assert client.get(
        f"/api/nodes/{protected['id']}", headers=headers
    ).status_code == 200
    children = client.get(
        f"/api/nodes/{protected['id']}/children", headers=headers
    )
    assert children.status_code == 200
    assert children.get_json()['children'][0]['id'] == child['id']
    assert client.get(
        f"/api/nodes/{protected['id']}/acl/panel", headers=headers
    ).status_code == 200


def test_regular_user_cannot_see_confidential(client, login, make_user):
    """普通用户看不到受保护分类，详情与申请都按不存在处理。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    protected = _category(
        client, admin_headers, '矩阵受保护二', confidential=True
    )
    user_headers = login(user)

    tree = client.get('/api/nodes/tree', headers=user_headers)
    assert all(
        item['id'] != protected['id'] for item in tree.get_json()['tree']
    )
    assert client.get(
        f"/api/nodes/{protected['id']}", headers=user_headers
    ).status_code == 404
    assert client.get(
        f"/api/nodes/{protected['id']}/children", headers=user_headers
    ).status_code == 404
    assert client.post(
        f"/api/nodes/{protected['id']}/access-requests",
        json={'reason': '需要查看'},
        headers=user_headers,
    ).status_code == 404
    search = client.get('/api/search?q=矩阵受保护二', headers=user_headers)
    assert search.status_code == 200
    assert search.get_json()['categories'] == []


def test_restricted_leaf_only_exposes_name_and_type(client, login, make_user):
    """非受保护但无权限的节点只暴露名称与类型。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    root = _category(client, admin_headers, '矩阵受限根')
    user_headers = login(user)

    tree = client.get('/api/nodes/tree', headers=user_headers)
    item = next(
        entry for entry in tree.get_json()['tree'] if entry['id'] == root['id']
    )
    assert item['permission'] is None
    assert item['restricted'] is True

    detail = client.get(f"/api/nodes/{root['id']}", headers=user_headers)
    assert detail.status_code == 200
    assert detail.get_json()['node']['restricted'] is True
    assert detail.get_json()['node']['name'] == '矩阵受限根'
    assert client.get(
        f"/api/nodes/{root['id']}/children", headers=user_headers
    ).status_code == 403
    restricted = client.get('/api/nodes/restricted', headers=user_headers)
    assert root['id'] in {
        entry['id'] for entry in restricted.get_json()['nodes']
    }


def test_group_view_can_read_but_not_edit(client, login, make_user, db_session):
    """组 view 权限可读树与行，但不能写或管理。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    root = _category(client, admin_headers, '矩阵观察组根')
    table = _table(client, admin_headers, root['id'])
    group = _group_with_user(db_session, '矩阵观察组', user)
    grant(
        db_session, db_session.get(Node, root['id']), group.id, 'view',
        principal_type='group',
    )
    db_session.flush()
    user_headers = login(user)

    tree = client.get('/api/nodes/tree', headers=user_headers)
    item = next(
        entry for entry in tree.get_json()['tree'] if entry['id'] == root['id']
    )
    assert item['permission'] == 'view'
    assert client.get(
        f"/api/tables/{table['id']}/rows", headers=user_headers
    ).status_code == 200
    assert client.post(
        f"/api/tables/{table['id']}/rows",
        json={'values': {'f_1': '只读'}},
        headers=user_headers,
    ).status_code == 403
    assert client.delete(
        f"/api/nodes/{root['id']}", headers=user_headers
    ).status_code == 403
    assert client.get(
        f"/api/nodes/{root['id']}/acl/panel", headers=user_headers
    ).status_code == 403


def test_group_edit_can_write_rows_but_not_manage(
    client, login, make_user, db_session
):
    """组 edit 权限可写行，但不能删除节点或查看授权面板。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    root = _category(client, admin_headers, '矩阵编辑组根')
    table = _table(client, admin_headers, root['id'])
    group = _group_with_user(db_session, '矩阵编辑组', user)
    grant(
        db_session, db_session.get(Node, root['id']), group.id, 'edit',
        principal_type='group',
    )
    db_session.flush()
    user_headers = login(user)

    created = client.post(
        f"/api/tables/{table['id']}/rows",
        json={'values': {'f_1': '可编辑'}},
        headers=user_headers,
    )
    assert created.status_code == 201
    assert created.get_json()['row']['f_1'] == '可编辑'
    assert client.delete(
        f"/api/nodes/{root['id']}", headers=user_headers
    ).status_code == 403
    assert client.get(
        f"/api/nodes/{root['id']}/acl/panel", headers=user_headers
    ).status_code == 403


def test_group_manage_can_grant_acl(client, login, make_user, db_session):
    """组 manage 权限可以查看授权面板并授出 view。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    target = make_user('carol')
    admin_headers = login(admin)
    root = _category(client, admin_headers, '矩阵管理组根')
    group = _group_with_user(db_session, '矩阵管理组', user)
    grant(
        db_session, db_session.get(Node, root['id']), group.id, 'manage',
        principal_type='group',
    )
    db_session.flush()
    user_headers = login(user)

    panel = client.get(
        f"/api/nodes/{root['id']}/acl/panel", headers=user_headers
    )
    assert panel.status_code == 200
    assert panel.get_json()['panel']['permission'] == 'manage'
    granted = client.post(
        f"/api/nodes/{root['id']}/acl",
        json={
            'principal_type': 'user',
            'principal_id': target.id,
            'permission': 'view',
        },
        headers=user_headers,
    )
    assert granted.status_code == 201
    assert granted.get_json()['message'] == '授权成功'


def test_recycle_bin_respects_manage_permission(
    client, login, make_user, db_session
):
    """回收站只向管理员或批次根节点的 manage 用户展示。"""
    admin = make_user('admin', role='admin')
    manager = make_user('bob')
    outsider = make_user('carol')
    admin_headers = login(admin)
    root = _category(client, admin_headers, '矩阵回收根')
    grant(
        db_session, db_session.get(Node, root['id']), manager.id, 'manage'
    )
    db_session.flush()
    deleted = client.delete(
        f"/api/nodes/{root['id']}", headers=admin_headers
    )
    assert deleted.status_code == 200

    manager_headers = login(manager)
    outsider_headers = login(outsider)
    admin_batches = client.get('/api/recycle-bin', headers=admin_headers)
    manager_batches = client.get('/api/recycle-bin', headers=manager_headers)
    outsider_batches = client.get('/api/recycle-bin', headers=outsider_headers)

    assert admin_batches.get_json()['total'] == 1
    assert manager_batches.get_json()['total'] == 1
    assert outsider_batches.get_json()['total'] == 0
