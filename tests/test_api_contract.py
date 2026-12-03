"""主链路 API 契约：鉴权、错误结构与关键字段。"""

from io import BytesIO

import pytest


def _category(client, headers, name='契约分类'):
    """通过接口创建根分类并返回节点 JSON。"""
    response = client.post('/api/nodes', json={
        'parent_id': None,
        'node_type': 'category',
        'name': name,
    }, headers=headers)
    assert response.status_code == 201, response.get_json()
    return response.get_json()['node']


def _table(client, headers, parent_id, name='契约表'):
    """通过接口创建资料表并返回元数据。"""
    response = client.post('/api/tables', json={
        'parent_id': parent_id,
        'display_name': name,
        'fields': [
            {'display_name': '姓名', 'field_type': 'text'},
            {'display_name': '数量', 'field_type': 'int'},
        ],
    }, headers=headers)
    assert response.status_code == 201, response.get_json()
    return response.get_json()['table']


def _document(client, headers, parent_id, title='契约文档'):
    """通过接口上传文档并返回文档 JSON。"""
    response = client.post('/api/documents', data={
        'parent_id': str(parent_id),
        'title': title,
        'file': (BytesIO(b'contract'), f'{title}.txt'),
    }, headers=headers, content_type='multipart/form-data')
    assert response.status_code == 201, response.get_json()
    return response.get_json()['document']


def test_unknown_api_returns_json_404(client):
    """未知 API 统一返回 JSON 404。"""
    response = client.get('/api/not-exist')

    assert response.status_code == 404
    assert response.get_json()['error'] == '接口不存在'


@pytest.mark.parametrize('method,path,expected', [
    ('get', '/api/nodes/tree', 401),
    ('get', '/api/search?q=x', 401),
    ('get', '/api/nodes/999999', 404),
])
def test_error_payload_has_error_key(client, login, make_user, method, path, expected):
    """错误响应必须包含可直接展示的 error 字段。"""
    headers = {}
    if expected != 401:
        admin = make_user('admin', role='admin')
        headers = login(admin)

    response = getattr(client, method)(path, headers=headers)
    payload = response.get_json()

    assert response.status_code == expected
    assert isinstance(payload, dict)
    assert payload.get('error')


def test_tree_and_children_expose_business_ids(client, login, make_user):
    """树节点与子节点接口必须带真实表/文档主键。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    root = _category(client, headers, '契约资料库')
    table = _table(client, headers, root['id'])
    document = _document(client, headers, root['id'])

    tree = client.get('/api/nodes/tree', headers=headers)
    assert tree.status_code == 200
    root_item = next(
        item for item in tree.get_json()['tree'] if item['id'] == root['id']
    )
    table_item = next(
        item for item in root_item['children'] if item['node_type'] == 'table'
    )
    document_item = next(
        item for item in root_item['children']
        if item['node_type'] == 'document'
    )
    assert table_item['table_id'] == table['id']
    assert document_item['document_id'] == document['id']

    children = client.get(
        f"/api/nodes/{root['id']}/children", headers=headers
    )
    assert children.status_code == 200
    child_items = children.get_json()['children']
    assert next(
        item for item in child_items if item['node_type'] == 'table'
    )['table_id'] == table['id']
    assert next(
        item for item in child_items if item['node_type'] == 'document'
    )['document_id'] == document['id']


def test_search_exposes_business_ids(client, login, make_user):
    """搜索结果必须带真实表/文档主键，供前端跳转。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    root = _category(client, headers, '契约搜索库')
    _table(client, headers, root['id'], '契约人员表')
    _document(client, headers, root['id'], '契约说明')

    response = client.get('/api/search?q=契约', headers=headers)

    assert response.status_code == 200
    payload = response.get_json()
    assert payload['tables']
    assert payload['documents']
    assert payload['tables'][0]['table_id'] is not None
    assert payload['documents'][0]['document_id'] is not None


def test_table_rows_are_flat_field_payload(client, login, make_user):
    """表行返回 f_1 扁平字段，不嵌套 values。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    root = _category(client, headers, '契约表库')
    table = _table(client, headers, root['id'])

    created = client.post(f"/api/tables/{table['id']}/rows", json={
        'values': {'f_1': '张三', 'f_2': 3},
    }, headers=headers)
    assert created.status_code == 201

    listed = client.get(
        f"/api/tables/{table['id']}/rows", headers=headers
    )
    assert listed.status_code == 200
    row = listed.get_json()['rows'][0]
    assert row['f_1'] == '张三'
    assert row['f_2'] == 3
    assert 'values' not in row
    assert row['id']
    assert row['_version'] == 0


def test_document_detail_contract(client, login, make_user):
    """文档详情包含权限、当前版本与版本列表。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    root = _category(client, headers, '契约文档库')
    document = _document(client, headers, root['id'])

    response = client.get(
        f"/api/documents/{document['id']}", headers=headers
    )

    assert response.status_code == 200
    payload = response.get_json()['document']
    for key in (
        'id', 'node_id', 'title', 'permission', 'current_version',
        'versions', 'can_preview', 'can_edit_text',
    ):
        assert key in payload
    assert payload['permission'] == 'manage'
    assert payload['current_version']['version_no'] == 1
    assert payload['versions'][0]['version_no'] == 1
