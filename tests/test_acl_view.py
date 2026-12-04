"""授权面板、继承链解释与受限节点列表测试。"""

import pytest

from backend.errors import ApiError
from backend.extensions import db
from backend.models.user_group import UserGroup, UserGroupMember
from backend.services.acl_view import (
    acl_panel,
    explain_permission,
    restricted_nodes,
)
from tests.helpers import create_node, grant


def test_explain_permission_shows_inheritance_chain(db_session, make_user):
    """解释结果包含每一级祖先的授权来源。"""
    user = make_user('bob')
    root = create_node(db_session, '根')
    child = create_node(db_session, '子', parent=root)
    grant(db_session, root, user.id, 'view')
    db_session.flush()

    result = explain_permission(user, child)

    assert result['effective'] == 'view'
    assert result['source_node_id'] == root.id
    assert [item['node_id'] for item in result['chain']] == [root.id, child.id]
    assert result['chain'][0]['permission'] == 'view'
    assert result['chain'][1]['permission'] is None


def test_explain_permission_includes_group_source(db_session, make_user):
    """组授权在解释中标注来源组。"""
    user = make_user('bob')
    group = UserGroup(name='研判组')
    db_session.add(group)
    db_session.flush()
    db_session.add(UserGroupMember(group_id=group.id, user_id=user.id))
    node = create_node(db_session, '项目')
    grant(db_session, node, group.id, 'edit', principal_type='group')
    db_session.flush()

    result = explain_permission(user, node)

    source = result['chain'][-1]
    assert result['effective'] == 'edit'
    assert source['source'] == 'group'
    assert source['group_name'] == '研判组'


def test_explain_permission_for_admin(db_session, make_user):
    """管理员解释为隐式 manage。"""
    admin = make_user('admin', role='admin')
    node = create_node(db_session, '项目')

    result = explain_permission(admin, node)

    assert result['effective'] == 'manage'
    assert result['implicit'] is True


def test_acl_panel_lists_direct_and_inherited(db_session, make_user):
    """授权面板区分直接授权与继承授权。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    root = create_node(db_session, '根')
    child = create_node(db_session, '子', parent=root)
    grant(db_session, root, user.id, 'view')
    grant(db_session, child, user.id, 'edit')
    db_session.flush()

    panel = acl_panel(admin, child)

    assert panel['node_id'] == child.id
    assert panel['direct'][0]['principal_name'] == 'bob'
    assert panel['direct'][0]['permission'] == 'edit'
    assert panel['inherited'][0]['node_id'] == root.id
    assert panel['inherited'][0]['permission'] == 'view'


def test_acl_panel_requires_manage(db_session, make_user):
    """非 manage 用户不能查看授权面板。"""
    user = make_user('bob')
    node = create_node(db_session, '项目')
    grant(db_session, node, user.id, 'edit')
    db_session.flush()

    with pytest.raises(ApiError) as exc:
        acl_panel(user, node)
    assert exc.value.status_code == 403
    assert '授权面板' in exc.value.message


def test_restricted_nodes_only_returns_no_permission(db_session, make_user):
    """受限节点列表只含非保密且无权限的节点。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    visible = create_node(db_session, '可见')
    restricted = create_node(db_session, '受限')
    create_node(db_session, '保密', is_confidential=True)
    grant(db_session, visible, user.id, 'view')
    db_session.flush()

    items = restricted_nodes(user)

    assert [item['id'] for item in items] == [restricted.id]
    assert items[0]['restricted'] is True


def test_restricted_endpoint(client, login, make_user):
    """接口返回受限节点列表。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    node = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': '受限分类',
    }, headers=admin_headers).get_json()['node']

    headers = login(user)
    response = client.get('/api/nodes/restricted', headers=headers)

    assert response.status_code == 200
    assert response.get_json()['nodes'][0]['id'] == node['id']


def test_explain_endpoint(client, login, make_user):
    """授权解释接口返回链式信息。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    node = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': '项目',
    }, headers=admin_headers).get_json()['node']
    client.post(f"/api/nodes/{node['id']}/acl", json={
        'principal_type': 'user', 'principal_id': user.id, 'permission': 'view',
    }, headers=admin_headers)

    headers = login(user)
    response = client.get(
        f"/api/nodes/{node['id']}/acl/explain", headers=headers
    )

    assert response.status_code == 200
    assert response.get_json()['explanation']['effective'] == 'view'
