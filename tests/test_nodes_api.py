"""节点树与节点 ACL 接口测试。"""

from backend.models.node import Node


def _create_category(client, headers, name, parent_id=None, confidential=False):
    """通过 API 创建分类并返回节点 JSON。"""
    response = client.post('/api/nodes', json={
        'parent_id': parent_id,
        'node_type': 'category',
        'name': name,
        'is_confidential': confidential,
    }, headers=headers)
    assert response.status_code == 201, response.get_json()
    return response.get_json()['node']


def test_admin_creates_category_tree(client, login, make_user):
    """管理员可以创建根分类与子分类，树接口返回嵌套结构。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    root = _create_category(client, headers, '重点人库')
    child = _create_category(client, headers, '研判报告', root['id'])

    response = client.get('/api/nodes/tree', headers=headers)

    assert response.status_code == 200
    tree = response.get_json()['tree']
    root_item = next(item for item in tree if item['id'] == root['id'])
    assert root_item['children'][0]['id'] == child['id']
    assert root_item['permission'] == 'manage'


def test_tree_exposes_table_and_document_ids(
    client, login, make_user, db_session
):
    """树节点附带真实表 ID 与文档 ID，供前端跳转详情页。"""
    from backend.models.document import Document
    from backend.models.table_meta import TableMeta

    admin = make_user('admin', role='admin')
    headers = login(admin)
    root = _create_category(client, headers, '资料库')
    table = client.post('/api/tables', json={
        'parent_id': root['id'],
        'display_name': '人员表',
        'fields': [{'display_name': '姓名', 'field_type': 'text'}],
    }, headers=headers)
    assert table.status_code == 201, table.get_json()
    table_id = table.get_json()['table']['id']

    document_node = Node(
        parent_id=root['id'],
        node_type='document',
        name='说明文档',
        path='',
        depth=2,
        sort_order=1,
        created_by=admin.id,
        updated_by=admin.id,
    )
    db_session.add(document_node)
    db_session.flush()
    document_node.path = f"/{root['id']}/{document_node.id}/"
    document = Document(node_id=document_node.id)
    db_session.add(document)
    db_session.flush()

    response = client.get('/api/nodes/tree', headers=headers)

    assert response.status_code == 200
    root_item = next(
        item for item in response.get_json()['tree'] if item['id'] == root['id']
    )
    table_item = next(
        item for item in root_item['children'] if item['node_type'] == 'table'
    )
    document_item = next(
        item for item in root_item['children'] if item['node_type'] == 'document'
    )
    assert table_item['table_id'] == table_id
    assert document_item['document_id'] == document.id
    assert TableMeta.query.filter_by(node_id=table_item['id']).one().id == table_id

    children = client.get(
        f"/api/nodes/{root['id']}/children", headers=headers
    )
    assert children.status_code == 200
    child_items = children.get_json()['children']
    assert next(
        item for item in child_items if item['node_type'] == 'table'
    )['table_id'] == table_id
    assert next(
        item for item in child_items if item['node_type'] == 'document'
    )['document_id'] == document.id


def test_admin_can_open_confidential_category(client, login, make_user):
    """管理员始终可以打开受保护分类及其子节点。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    root = _create_category(client, headers, '资料库')
    protected = _create_category(
        client, headers, '受保护资料', root['id'], confidential=True
    )
    child = _create_category(client, headers, '内部子分类', protected['id'])

    detail = client.get(f"/api/nodes/{protected['id']}", headers=headers)
    children = client.get(
        f"/api/nodes/{protected['id']}/children", headers=headers
    )

    assert detail.status_code == 200, detail.get_json()
    assert detail.get_json()['node']['permission'] == 'manage'
    assert children.status_code == 200, children.get_json()
    assert children.get_json()['children'][0]['id'] == child['id']


def test_regular_user_cannot_create_in_other_category(
    client, login, make_user
):
    """无 manage 权限的普通用户不能在他人的分类下创建节点。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    root = _create_category(client, admin_headers, '项目')
    user_headers = login(user)

    response = client.post('/api/nodes', json={
        'parent_id': root['id'],
        'node_type': 'category',
        'name': '越权分类',
    }, headers=user_headers)

    assert response.status_code == 403
    assert '权限' in response.get_json()['error']


def test_restricted_and_confidential_nodes_in_tree(
    client, login, make_user, db_session
):
    """普通无权限节点是受限叶子，保密节点完全不出现。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    restricted = _create_category(client, admin_headers, '受限分类')
    _create_category(client, admin_headers, '公开文档', restricted['id'])
    confidential = _create_category(
        client, admin_headers, '保密分类', confidential=True
    )
    user_headers = login(user)

    tree = client.get('/api/nodes/tree', headers=user_headers).get_json()['tree']
    names = [item['name'] for item in tree]

    assert '受限分类' in names
    assert '保密分类' not in names
    restricted_item = next(item for item in tree if item['id'] == restricted['id'])
    assert restricted_item['restricted'] is True
    assert restricted_item['children'] == []

    detail = client.get(f"/api/nodes/{confidential['id']}", headers=user_headers)
    assert detail.status_code == 404


def test_acl_grant_enables_subtree_access(client, login, make_user, db_session):
    """管理员授权 view 后，用户可看到节点详情与子树。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    root = _create_category(client, admin_headers, '项目')
    child = _create_category(client, admin_headers, '子分类', root['id'])

    response = client.post(
        f"/api/nodes/{root['id']}/acl",
        json={
            'principal_type': 'user',
            'principal_id': user.id,
            'permission': 'view',
        },
        headers=admin_headers,
    )
    assert response.status_code == 201

    user_headers = login(user)
    detail = client.get(f"/api/nodes/{child['id']}", headers=user_headers)
    assert detail.status_code == 200
    assert detail.get_json()['node']['permission'] == 'view'


def test_manage_grant_allows_creating_child(client, login, make_user):
    """获得 manage 的用户可以在该分类下创建子分类。"""
    admin = make_user('admin', role='admin')
    user = make_user('manager')
    admin_headers = login(admin)
    root = _create_category(client, admin_headers, '项目')
    client.post(
        f"/api/nodes/{root['id']}/acl",
        json={
            'principal_type': 'user',
            'principal_id': user.id,
            'permission': 'manage',
        },
        headers=admin_headers,
    )

    user_headers = login(user)
    child = _create_category(client, user_headers, '子项目', root['id'])

    assert child['parent_id'] == root['id']


def test_acl_revoke_removes_access(client, login, make_user):
    """撤销授权后，用户重新变为无权限。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    root = _create_category(client, admin_headers, '项目')
    client.post(
        f"/api/nodes/{root['id']}/acl",
        json={'principal_type': 'user', 'principal_id': user.id, 'permission': 'view'},
        headers=admin_headers,
    )
    user_headers = login(user)
    assert client.get(f"/api/nodes/{root['id']}", headers=user_headers).status_code == 200

    response = client.delete(
        f"/api/nodes/{root['id']}/acl?principal_type=user&principal_id={user.id}",
        headers=admin_headers,
    )
    assert response.status_code == 200
    detail = client.get(f"/api/nodes/{root['id']}", headers=user_headers)
    assert detail.status_code == 200
    assert detail.get_json()['node']['restricted'] is True
    assert detail.get_json()['node']['permission'] is None


def test_move_endpoint_updates_path(client, login, make_user, db_session):
    """PUT 移动节点后，子树 path 同步更新并写审计。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    old_root = _create_category(client, headers, '旧根')
    new_root = _create_category(client, headers, '新根')
    moved = _create_category(client, headers, '移动节点', old_root['id'])

    response = client.put(
        f"/api/nodes/{moved['id']}",
        json={'parent_id': new_root['id']},
        headers=headers,
    )

    assert response.status_code == 200
    db_session.expire_all()
    node = db_session.get(Node, moved['id'])
    assert node.path == f"/{new_root['id']}/{moved['id']}/"
    assert node.depth == 2


def test_delete_endpoint_returns_batch_id(client, login, make_user, db_session):
    """删除分类返回批次号，子树全部进入回收站。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    root = _create_category(client, headers, '待删除')
    child = _create_category(client, headers, '子节点', root['id'])

    response = client.delete(f"/api/nodes/{root['id']}", headers=headers)

    assert response.status_code == 200
    payload = response.get_json()
    assert payload['deleted_count'] == 2
    db_session.expire_all()
    assert db_session.get(Node, child['id']).delete_batch_id == payload['batch_id']


def test_grant_acl_without_principal_id_returns_400(client, login, make_user):
    """授权缺少 principal_id 时应返回 400，而不是 500。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    root = _create_category(client, headers, '项目')

    response = client.post(
        f"/api/nodes/{root['id']}/acl",
        json={'principal_type': 'user', 'permission': 'view'},
        headers=headers,
    )

    assert response.status_code == 400
    assert 'principal_id' in response.get_json()['error']


def test_confidential_ancestor_blocks_granted_grandchild_api(
    client, login, make_user
):
    """祖先保密且用户对其无 view 时，单独授权的孙节点也必须 404。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    secret = _create_category(client, admin_headers, '保密根', confidential=True)
    middle = _create_category(client, admin_headers, '中间层', secret['id'])
    leaf = _create_category(client, admin_headers, '叶子', middle['id'])
    client.post(
        f"/api/nodes/{leaf['id']}/acl",
        json={'principal_type': 'user', 'principal_id': user.id, 'permission': 'view'},
        headers=admin_headers,
    )

    user_headers = login(user)
    detail = client.get(f"/api/nodes/{leaf['id']}", headers=user_headers)
    children = client.get(
        f"/api/nodes/{middle['id']}/children", headers=user_headers
    )

    assert detail.status_code == 404
    assert detail.get_json()['error'] == '节点不存在'
    assert children.status_code == 404
    assert children.get_json()['error'] == '节点不存在'


def test_manage_user_can_list_grant_principals(client, login, make_user):
    """普通 manage 用户可以列出可授权主体，但只返回精简字段。"""
    admin = make_user('admin', role='admin')
    manager = make_user('manager')
    target = make_user('target')
    admin_headers = login(admin)
    root = _create_category(client, admin_headers, '授权主体根')
    client.post(f"/api/nodes/{root['id']}/acl", json={
        'principal_type': 'user',
        'principal_id': manager.id,
        'permission': 'manage',
    }, headers=admin_headers)
    group = client.post('/api/admin/groups', json={
        'name': '授权主体组',
    }, headers=admin_headers)
    assert group.status_code == 201

    headers = login(manager)
    response = client.get(
        f"/api/nodes/{root['id']}/acl/principals", headers=headers
    )

    assert response.status_code == 200, response.get_json()
    payload = response.get_json()
    user_names = {item['name'] for item in payload['users']}
    group_names = {item['name'] for item in payload['groups']}
    assert target.username in user_names
    assert '授权主体组' in group_names
    # Task7 起用户项额外带 status（供前端展示/自检），组仍只有 id 与 name
    assert all(set(item) == {'id', 'name', 'status'} for item in payload['users'])
    assert all(set(item) == {'id', 'name'} for item in payload['groups'])
    assert payload['total'] >= 1
    assert payload['page'] == 1
    assert payload['page_size'] == 20


def test_acl_panel_principals_requires_manage(client, login, make_user):
    """view 用户不能调用可授权主体接口。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    root = _create_category(client, admin_headers, '授权主体受限根')
    client.post(f"/api/nodes/{root['id']}/acl", json={
        'principal_type': 'user',
        'principal_id': user.id,
        'permission': 'view',
    }, headers=admin_headers)

    headers = login(user)
    response = client.get(
        f"/api/nodes/{root['id']}/acl/principals", headers=headers
    )

    assert response.status_code == 403
    assert '权限' in response.get_json()['error']
