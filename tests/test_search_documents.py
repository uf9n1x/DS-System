"""全局搜索：分类、表、文档正文与权限裁剪。"""

import pytest

from backend.models.document import Document, DocumentVersion
from backend.services.documents import create_document
from backend.services.search import (
    build_snippet,
    global_search,
    search_categories,
    search_documents,
)
from backend.services.tables import create_table
from tests.helpers import create_node, grant


def test_build_snippet_centers_keyword():
    """摘要保留关键词前后 30 字。"""
    text = '前' * 50 + '关键词' + '后' * 50
    snippet = build_snippet(text, '关键词')
    assert '关键词' in snippet
    assert len(snippet) <= 30 * 2 + len('关键词') + 4
    assert snippet.startswith('…')
    assert snippet.endswith('…')


def test_build_snippet_handles_short_text():
    """短文本不添加省略号。"""
    assert build_snippet('关键词', '关键词') == '关键词'


def test_search_categories_only_returns_visible(app, db_session, make_user):
    """分类搜索只返回有 view 权限的节点。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    visible = create_node(db_session, '重点人库')
    create_node(db_session, '重点人库内部', parent=visible)
    hidden = create_node(db_session, '重点人库密档', is_confidential=True)
    grant(db_session, visible, user.id, 'view')
    db_session.commit()

    results = search_categories(user, '重点人库')

    ids = [item['id'] for item in results]
    assert visible.id in ids
    assert hidden.id not in ids


def test_search_documents_hits_title_and_content(app, db_session, make_user):
    """文档标题与正文都能命中。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    parent = create_node(db_session, '项目')
    create_document(admin, parent.id, '研判报告', '这里是现场照片说明'.encode(), 'a.txt')
    grant(db_session, parent, user.id, 'view')
    db_session.commit()

    by_title = search_documents(user, '研判')
    by_content = search_documents(user, '现场照片')

    assert by_title and by_title[0]['title'] == '研判报告'
    assert by_content and '现场照片' in by_content[0]['snippet']


def test_search_documents_hides_confidential(app, db_session, make_user):
    """保密文档对无权限用户不参与搜索。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    parent = create_node(db_session, '项目', is_confidential=True)
    create_document(admin, parent.id, '受保护报告', '受保护正文'.encode(), 'a.txt')
    db_session.commit()

    assert search_documents(user, '受保护') == []


def test_global_search_groups_by_type(app, db_session, make_user):
    """全局搜索按分类、表、文档分组。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    create_table(admin, parent.id, '人员表', '', [
        {'display_name': '姓名', 'field_type': 'text'},
    ])
    create_document(admin, parent.id, '说明', '人员表使用说明'.encode(), 'a.txt')
    db_session.commit()

    result = global_search(admin, '人员表')

    assert result['tables'][0]['title'] == '人员表'
    assert result['tables'][0]['table_id'] is not None
    assert result['documents'][0]['title'] == '说明'
    assert result['documents'][0]['document_id'] is not None
    assert 'categories' in result


def test_search_api_requires_query(client, login, make_user):
    """空关键词返回 400。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)

    response = client.get('/api/search?q=', headers=headers)

    assert response.status_code == 400
    assert '关键词' in response.get_json()['error']


def test_search_api_returns_grouped_result(client, login, make_user):
    """接口返回三组结果与总数。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    parent = create_node_from_api(client, headers, '项目')
    client.post('/api/documents', data={
        'parent_id': str(parent['id']),
        'title': '项目说明',
        'file': (__import__('io').BytesIO('项目说明正文'.encode()), 'a.txt'),
    }, headers=headers, content_type='multipart/form-data')

    response = client.get('/api/search?q=项目', headers=headers)

    assert response.status_code == 200
    payload = response.get_json()
    assert payload['total'] >= 2
    assert payload['categories']


def create_node_from_api(client, headers, name):
    """通过接口建根分类，供搜索用例使用。"""
    response = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': name,
    }, headers=headers)
    assert response.status_code == 201
    return response.get_json()['node']
