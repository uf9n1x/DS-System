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
    assert restore.status_code in (403, 404)
