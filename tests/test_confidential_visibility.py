"""祖先保密节点的统一可见性门控测试。"""

from io import BytesIO

from backend.models.acl import NodeAcl
from backend.models.node import Node
from tests.helpers import grant


def _create_secure_tree(client, admin_headers, name='保密根'):
    """构造保密根分类及其下的资料表与文档。"""
    secret = client.post('/api/nodes', json={
        'parent_id': None,
        'node_type': 'category',
        'name': name,
        'is_confidential': True,
    }, headers=admin_headers)
    assert secret.status_code == 201, secret.get_json()
    secret_node = secret.get_json()['node']

    table = client.post('/api/tables', json={
        'parent_id': secret_node['id'],
        'display_name': f'{name}-资料表',
        'fields': [
            {'display_name': '姓名', 'field_type': 'text'},
            {'display_name': '数量', 'field_type': 'int'},
        ],
    }, headers=admin_headers)
    assert table.status_code == 201, table.get_json()
    table_meta = table.get_json()['table']

    row = client.post(f"/api/tables/{table_meta['id']}/rows", json={
        'values': {'f_1': '绝密行', 'f_2': 1},
    }, headers=admin_headers)
    assert row.status_code == 201, row.get_json()

    document = client.post('/api/documents', data={
        'parent_id': str(secret_node['id']),
        'title': f'{name}-文档',
        'file': (BytesIO('绝密正文'.encode()), '绝密.txt'),
    }, headers=admin_headers, content_type='multipart/form-data')
    assert document.status_code == 201, document.get_json()

    return {
        'secret': secret_node,
        'table': table_meta,
        'row': row.get_json()['row'],
        'document': document.get_json()['document'],
    }


def _grant_child_nodes(client, admin_headers, user_id, tree):
    """给用户直接授予子表与子文档 view，但不授予保密祖先。"""
    for node_id in (tree['table']['node_id'], tree['document']['node_id']):
        response = client.post(f'/api/nodes/{node_id}/acl', json={
            'principal_type': 'user',
            'principal_id': user_id,
            'permission': 'view',
        }, headers=admin_headers)
        assert response.status_code == 201, response.get_json()


def test_confidential_ancestor_blocks_table_direct_access(
    client, login, make_user
):
    """保密祖先下单独授权的表详情与行必须 404。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    tree = _create_secure_tree(client, admin_headers)
    _grant_child_nodes(client, admin_headers, user.id, tree)
    headers = login(user)

    detail = client.get(f"/api/tables/{tree['table']['id']}", headers=headers)
    rows = client.get(
        f"/api/tables/{tree['table']['id']}/rows", headers=headers
    )
    export = client.get(
        f"/api/tables/{tree['table']['id']}/export?format=xlsx", headers=headers
    )

    assert detail.status_code == 404
    assert detail.get_json()['error'] == '资料表不存在'
    assert rows.status_code == 404
    assert export.status_code == 404


def test_confidential_ancestor_blocks_document_download_and_preview(
    client, login, make_user
):
    """保密祖先下单独授权的文档详情、下载与预览必须 404。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    tree = _create_secure_tree(client, admin_headers)
    _grant_child_nodes(client, admin_headers, user.id, tree)
    headers = login(user)
    document = tree['document']
    version_id = document['versions'][0]['id']

    detail = client.get(f"/api/documents/{document['id']}", headers=headers)
    download = client.get(
        f"/api/documents/{document['id']}/versions/{version_id}/download",
        headers=headers,
    )
    preview = client.get(
        f"/api/documents/{document['id']}/versions/{version_id}/preview",
        headers=headers,
    )

    assert detail.status_code == 404
    assert detail.get_json()['error'] == '文档不存在'
    assert download.status_code == 404
    assert download.get_json()['error'] == '文档不存在'
    assert preview.status_code == 404
    assert preview.get_json()['error'] == '文档不存在'


def test_confidential_ancestor_blocks_attachment_and_acl_panel(
    client, login, make_user, db_session
):
    """保密祖先下的附件下载与授权面板必须 404。"""
    from backend.models.attachment import Attachment

    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    tree = _create_secure_tree(client, admin_headers)
    _grant_child_nodes(client, admin_headers, user.id, tree)
    table_id = tree['table']['id']

    field = next(
        item for item in tree['table']['fields'] if item['field_type'] == 'text'
    )
    attachment = Attachment(
        scope='row',
        table_meta_id=table_id,
        row_id=tree['row']['id'],
        field_id=field['id'],
        filename='绝密附件.txt',
        stored_name='attachments/missing.txt',
        size=1,
        uploaded_by=admin.id,
    )
    db_session.add(attachment)
    db_session.flush()

    headers = login(user)
    download = client.get(
        f"/api/tables/{table_id}/rows/{tree['row']['id']}/attachments/"
        f"{attachment.id}/download",
        headers=headers,
    )
    panel = client.get(
        f"/api/nodes/{tree['table']['node_id']}/acl/panel", headers=headers
    )

    assert download.status_code == 404
    assert download.get_json()['error'] == '资料表不存在'
    assert panel.status_code == 404
    assert panel.get_json()['error'] == '节点不存在'


def test_confidential_ancestor_with_view_still_allows_subtree(
    client, login, make_user, db_session
):
    """用户已获保密祖先 view 时，子树访问不能被误伤。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    tree = _create_secure_tree(client, admin_headers)
    secret_node = db_session.get(Node, tree['secret']['id'])
    grant(db_session, secret_node, user.id, 'view')
    db_session.flush()

    headers = login(user)
    detail = client.get(f"/api/tables/{tree['table']['id']}", headers=headers)
    rows = client.get(
        f"/api/tables/{tree['table']['id']}/rows", headers=headers
    )
    document = client.get(
        f"/api/documents/{tree['document']['id']}", headers=headers
    )

    assert detail.status_code == 200
    assert rows.status_code == 200
    assert rows.get_json()['rows'][0]['f_1'] == '绝密行'
    assert document.status_code == 200
    assert document.get_json()['document']['permission'] == 'view'


def test_confidential_ancestor_hides_recycle_batch(
    client, login, make_user
):
    """保密祖先下的表删除批次，对无祖先权限用户不可见也不可恢复。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    tree = _create_secure_tree(client, admin_headers, name='保密回收根')
    _grant_child_nodes(client, admin_headers, user.id, tree)
    table_id = tree['table']['id']

    deleted = client.delete(f'/api/tables/{table_id}', headers=admin_headers)
    assert deleted.status_code == 200, deleted.get_json()
    batch_id = deleted.get_json()['batch_id']

    headers = login(user)
    listing = client.get('/api/recycle-bin', headers=headers)
    restore = client.post(
        f'/api/recycle-bin/{batch_id}/restore', headers=headers
    )

    assert listing.status_code == 200
    assert listing.get_json()['total'] == 0
    # Task4 定稿：保密不可见统一按“不存在”处理，必须是 404 而非 403
    assert restore.status_code == 404
    assert restore.get_json()['error'] == '回收站条目不存在'


def _create_nested_secure_tree(client, admin_headers, name='继承保密'):
    """
    构造“外层非保密分类 → 内层保密分类 → 资料表/文档”的三层结构。

    用于验证“仅凭外层继承的 view 是否可见保密子树”（阶段十二 D-1 口径 A）。
    """
    outer = client.post('/api/nodes', json={
        'parent_id': None,
        'node_type': 'category',
        'name': f'{name}-外层',
    }, headers=admin_headers)
    assert outer.status_code == 201, outer.get_json()
    outer_node = outer.get_json()['node']

    inner = client.post('/api/nodes', json={
        'parent_id': outer_node['id'],
        'node_type': 'category',
        'name': f'{name}-保密内层',
        'is_confidential': True,
    }, headers=admin_headers)
    assert inner.status_code == 201, inner.get_json()
    inner_node = inner.get_json()['node']

    table = client.post('/api/tables', json={
        'parent_id': inner_node['id'],
        'display_name': f'{name}-资料表',
        'fields': [
            {'display_name': '姓名', 'field_type': 'text'},
            {'display_name': '数量', 'field_type': 'int'},
        ],
    }, headers=admin_headers)
    assert table.status_code == 201, table.get_json()
    table_meta = table.get_json()['table']

    row = client.post(f"/api/tables/{table_meta['id']}/rows", json={
        'values': {'f_1': '继承可见行', 'f_2': 2},
    }, headers=admin_headers)
    assert row.status_code == 201, row.get_json()

    document = client.post('/api/documents', data={
        'parent_id': str(inner_node['id']),
        'title': f'{name}-文档',
        'file': (BytesIO('继承可见正文'.encode()), '继承可见.txt'),
    }, headers=admin_headers, content_type='multipart/form-data')
    assert document.status_code == 201, document.get_json()

    return {
        'outer': outer_node,
        'inner': inner_node,
        'table': table_meta,
        'row': row.get_json()['row'],
        'document': document.get_json()['document'],
    }


def _grant_node_view(client, admin_headers, node_id, user_id):
    """给指定节点授予用户 view。"""
    response = client.post(f'/api/nodes/{node_id}/acl', json={
        'principal_type': 'user',
        'principal_id': user_id,
        'permission': 'view',
    }, headers=admin_headers)
    assert response.status_code == 201, response.get_json()


def test_confidential_ancestor_with_inherited_view_allows_subtree(
    client, login, make_user
):
    """仅从外层非保密分类继承 view 的用户，必须能看到保密子树（D-1 口径 A）。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    tree = _create_nested_secure_tree(client, admin_headers)
    _grant_node_view(client, admin_headers, tree['outer']['id'], user.id)

    headers = login(user)
    detail = client.get(f"/api/nodes/{tree['inner']['id']}", headers=headers)
    children = client.get(
        f"/api/nodes/{tree['outer']['id']}/children", headers=headers
    )

    assert detail.status_code == 200, detail.get_json()
    assert detail.get_json()['node']['permission'] == 'view'
    assert children.status_code == 200
    names = [item['name'] for item in children.get_json()['children']]
    assert tree['inner']['name'] in names


def test_inherited_view_allows_table_rows_and_document_download(
    client, login, make_user
):
    """继承 view 后，保密子树内的表、行、导出与文档下载都可用。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    tree = _create_nested_secure_tree(client, admin_headers)
    _grant_node_view(client, admin_headers, tree['outer']['id'], user.id)

    headers = login(user)
    table = client.get(f"/api/tables/{tree['table']['id']}", headers=headers)
    rows = client.get(
        f"/api/tables/{tree['table']['id']}/rows", headers=headers
    )
    export = client.get(
        f"/api/tables/{tree['table']['id']}/export?format=csv", headers=headers
    )
    document = tree['document']
    version_id = document['versions'][0]['id']
    doc_detail = client.get(f"/api/documents/{document['id']}", headers=headers)
    download = client.get(
        f"/api/documents/{document['id']}/versions/{version_id}/download",
        headers=headers,
    )

    assert table.status_code == 200, table.get_json()
    assert rows.status_code == 200, rows.get_json()
    assert rows.get_json()['rows'][0]['f_1'] == '继承可见行'
    assert export.status_code == 200
    assert doc_detail.status_code == 200, doc_detail.get_json()
    assert download.status_code == 200
    assert download.get_data().decode() == '继承可见正文'


def test_tree_nodes_are_all_directly_openable(client, login, make_user):
    """树里能看到的每个节点，详情接口都必须能打开（树与门控口径一致）。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    tree = _create_nested_secure_tree(client, admin_headers)
    _grant_node_view(client, admin_headers, tree['outer']['id'], user.id)

    headers = login(user)
    response = client.get('/api/nodes/tree', headers=headers)
    assert response.status_code == 200

    seen = []

    def walk(items):
        for item in items:
            seen.append(item)
            walk(item.get('children') or [])

    walk(response.get_json()['tree'])
    assert seen, '树不应为空'

    for item in seen:
        detail = client.get(f"/api/nodes/{item['id']}", headers=headers)
        assert detail.status_code == 200, item['name']
        assert detail.get_json()['node']['restricted'] is False, item['name']


def test_confidential_ancestor_without_any_permission_still_404(
    client, login, make_user
):
    """完全无授权的用户，保密子树仍必须全部 404（D-1 口径 A 的回归护栏）。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    tree = _create_nested_secure_tree(client, admin_headers)

    headers = login(user)
    detail = client.get(f"/api/nodes/{tree['inner']['id']}", headers=headers)
    table = client.get(f"/api/tables/{tree['table']['id']}", headers=headers)
    document = client.get(f"/api/documents/{tree['document']['id']}", headers=headers)
    access_request = client.post(
        f"/api/nodes/{tree['inner']['id']}/access-requests",
        json={'reason': '想申请保密内层'},
        headers=headers,
    )

    assert detail.status_code == 404
    assert detail.get_json()['error'] == '节点不存在'
    assert table.status_code == 404
    assert table.get_json()['error'] == '资料表不存在'
    assert document.status_code == 404
    assert document.get_json()['error'] == '文档不存在'
    assert access_request.status_code == 404


def test_children_endpoint_visible_when_view_inherited(client, login,
                                                       make_user):
    """继承 view 的用户打开保密分类的 children 必须 200（Task1 遗漏点）。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    tree = _create_nested_secure_tree(client, admin_headers, name='子节点继承')
    headers = login(user)
    grant = client.post(
        f"/api/nodes/{tree['outer']['id']}/acl",
        json={
            'principal_type': 'user',
            'principal_id': user.id,
            'permission': 'view',
        },
        headers=admin_headers,
    )
    assert grant.status_code == 201

    response = client.get(
        f"/api/nodes/{tree['inner']['id']}/children", headers=headers
    )

    assert response.status_code == 200, response.get_json()
    names = [item['name'] for item in response.get_json()['children']]
    assert tree['table']['display_name'] in names or tree['document']['title'] in names


def test_children_endpoint_404_without_any_grant(client, login, make_user):
    """整条祖先链都无 view 时 children 仍 404（不泄露存在性）。"""
    admin = make_user('admin', role='admin')
    outsider = make_user('outsider')
    tree = _create_nested_secure_tree(client, login(admin), name='子节点保密')

    response = client.get(
        f"/api/nodes/{tree['inner']['id']}/children",
        headers=login(outsider),
    )

    assert response.status_code == 404


def test_search_finds_nodes_under_confidential_with_inherited_view(
        client, login, make_user):
    """继承 view 的用户能搜到保密子树里的内容（Task1 遗漏点）。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    tree = _create_nested_secure_tree(client, admin_headers, name='搜索继承')
    client.post(
        f"/api/nodes/{tree['outer']['id']}/acl",
        json={
            'principal_type': 'user',
            'principal_id': user.id,
            'permission': 'view',
        },
        headers=admin_headers,
    )

    response = client.get(
        f"/api/search?q={tree['table']['display_name']}", headers=login(user)
    )

    assert response.status_code == 200
    payload = response.get_json()
    # 搜索结果的表项统一用 title 字段承载显示名
    titles = [item['title'] for item in payload.get('tables', [])]
    assert tree['table']['display_name'] in titles


def test_search_hides_confidential_without_grant(client, login, make_user):
    """无授权用户搜不到保密子树内容。"""
    admin = make_user('admin', role='admin')
    outsider = make_user('outsider')
    tree = _create_nested_secure_tree(client, login(admin), name='搜索保密')

    response = client.get(
        f"/api/search?q={tree['table']['display_name']}", headers=login(outsider)
    )

    assert response.status_code == 200
    payload = response.get_json()
    titles = [item['title'] for item in payload.get('categories', [])]
    titles += [item['title'] for item in payload.get('tables', [])]
    titles += [item['title'] for item in payload.get('documents', [])]
    assert tree['table']['display_name'] not in titles
