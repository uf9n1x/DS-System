"""ACL 继承、组并集、移动后重算测试。"""

from backend.services.acl import effective_permission, effective_permission_map
from tests.helpers import create_node, grant


def test_direct_grant_is_visible(db_session, make_user):
    """节点上的直接授权立即生效。"""
    user = make_user('alice')
    node = create_node(db_session, '项目A')
    grant(db_session, node, user.id, 'view')

    assert effective_permission(user, node) == 'view'


def test_permission_inherits_to_descendants(db_session, make_user):
    """父分类授权会向整棵子树继承。"""
    user = make_user('alice')
    parent = create_node(db_session, '项目A')
    child = create_node(db_session, '子分类', parent=parent)
    grandchild = create_node(db_session, '文档', 'document', parent=child)
    grant(db_session, parent, user.id, 'edit')

    assert effective_permission(user, child) == 'edit'
    assert effective_permission(user, grandchild) == 'edit'


def test_strongest_permission_wins(db_session, make_user):
    """祖先与自身授权取最大值，不做拒绝规则。"""
    user = make_user('alice')
    parent = create_node(db_session, '项目A')
    child = create_node(db_session, '子分类', parent=parent)
    grant(db_session, parent, user.id, 'view')
    grant(db_session, child, user.id, 'manage')

    assert effective_permission(user, child) == 'manage'


def test_user_and_group_grants_are_unioned(db_session, make_user):
    """个人授权与组授权取并集。"""
    from backend.models.user_group import UserGroup, UserGroupMember

    user = make_user('alice')
    group = UserGroup(name='项目组')
    db_session.add(group)
    db_session.flush()
    db_session.add(UserGroupMember(group_id=group.id, user_id=user.id))
    db_session.flush()
    node = create_node(db_session, '项目A')
    grant(db_session, node, user.id, 'view')
    grant(db_session, node, group.id, 'edit', principal_type='group')

    assert effective_permission(user, node) == 'edit'


def test_admin_always_has_manage(db_session, make_user):
    """管理员对所有节点隐式拥有 manage。"""
    admin = make_user('admin', role='admin')
    node = create_node(db_session, '项目A')

    assert effective_permission(admin, node) == 'manage'


def test_no_grant_returns_none(db_session, make_user):
    """没有任何授权时有效权限为空。"""
    user = make_user('alice')
    node = create_node(db_session, '项目A')

    assert effective_permission(user, node) is None


def test_deleted_node_returns_none_by_default(db_session, make_user):
    """默认不把已删除节点计入权限判断。"""
    from datetime import datetime

    user = make_user('alice')
    node = create_node(db_session, '项目A')
    grant(db_session, node, user.id, 'manage')
    node.deleted_at = datetime.now()
    db_session.flush()

    assert effective_permission(user, node) is None
    assert effective_permission(user, node, include_deleted=True) == 'manage'


def test_move_recalculates_permission_from_new_parent(db_session, make_user):
    """节点移动到新父链后，旧父链授权不再生效。"""
    user = make_user('alice')
    old_parent = create_node(db_session, '旧分类')
    new_parent = create_node(db_session, '新分类')
    child = create_node(db_session, '子分类', parent=old_parent)
    grant(db_session, old_parent, user.id, 'manage')
    assert effective_permission(user, child) == 'manage'

    child.parent_id = new_parent.id
    child.path = f'{new_parent.path}{child.id}/'
    child.depth = 2
    db_session.flush()

    assert effective_permission(user, child) is None


def test_batch_permission_map_matches_single_calculation(db_session, make_user):
    """批量权限计算与单节点计算保持一致。"""
    user = make_user('alice')
    root = create_node(db_session, '根')
    child = create_node(db_session, '子', parent=root)
    grant(db_session, root, user.id, 'view')

    result = effective_permission_map(user, [root, child])

    assert result == {root.id: 'view', child.id: 'view'}
