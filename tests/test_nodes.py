"""节点创建、层级限制、移动与树裁剪测试。"""

import pytest

from backend.errors import ApiError
from backend.models.node import Node
from backend.services.acl import effective_permission
from backend.services.nodes import (
    MAX_CHILDREN,
    build_tree,
    create_node,
    move_node,
    rename_node,
    soft_delete_subtree,
)
from tests.helpers import create_node as raw_node
from tests.helpers import grant


def test_create_root_and_child_path(db_session, make_user):
    """根分类与子分类的 path/depth 正确生成。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '重点人库')
    child = create_node(admin, root.id, 'category', '研判报告')

    assert root.path == f'/{root.id}/'
    assert root.depth == 1
    assert child.path == f'/{root.id}/{child.id}/'
    assert child.depth == 2


def test_depth_limit(db_session, make_user):
    """超过 5 层时拒绝创建。"""
    admin = make_user('admin', role='admin')
    parent = None
    for index in range(5):
        parent = create_node(admin, parent.id if parent else None, 'category', f'L{index}')

    with pytest.raises(ApiError) as exc:
        create_node(admin, parent.id, 'category', 'L6')

    assert exc.value.status_code == 400
    assert '5 层' in exc.value.message


def test_sibling_category_name_unique(db_session, make_user):
    """同一父节点下分类名不能重复，不同父节点可以重复。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '根')
    create_node(admin, root.id, 'category', '项目A')

    with pytest.raises(ApiError) as exc:
        create_node(admin, root.id, 'category', '项目A')
    assert exc.value.status_code == 409
    assert '已存在' in exc.value.message

    other = create_node(admin, None, 'category', '另一个根')
    create_node(admin, other.id, 'category', '项目A')


def test_table_display_name_unique_globally(db_session, make_user):
    """资料表显示名全库唯一，文档允许重名。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '根')
    create_node(admin, root.id, 'table', '人员表')

    with pytest.raises(ApiError) as exc:
        create_node(admin, root.id, 'table', '人员表')
    assert exc.value.status_code == 409
    assert '已存在' in exc.value.message

    create_node(admin, root.id, 'document', '报告.docx')
    create_node(admin, root.id, 'document', '报告.docx')


def test_children_limit(db_session, make_user):
    """同一父节点下最多 200 个子节点。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '根')
    for index in range(MAX_CHILDREN):
        create_node(admin, root.id, 'document', f'文档{index}.txt')

    with pytest.raises(ApiError) as exc:
        create_node(admin, root.id, 'document', '溢出.txt')

    assert exc.value.status_code == 409
    assert '最多' in exc.value.message


def test_move_updates_whole_subtree(db_session, make_user):
    """移动分类后，子树 path 与 depth 同步更新。"""
    admin = make_user('admin', role='admin')
    old_parent = create_node(admin, None, 'category', '旧根')
    new_parent = create_node(admin, None, 'category', '新根')
    moved = create_node(admin, old_parent.id, 'category', '移动分类')
    child = create_node(admin, moved.id, 'category', '子分类')

    move_node(admin, moved, new_parent.id)
    db_session.expire_all()

    assert moved.path == f'/{new_parent.id}/{moved.id}/'
    assert moved.depth == 2
    assert child.path == f'/{new_parent.id}/{moved.id}/{child.id}/'
    assert child.depth == 3


def test_move_into_own_subtree_is_rejected(db_session, make_user):
    """不能把节点移动到自身或后代节点下。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '根')
    child = create_node(admin, root.id, 'category', '子')

    with pytest.raises(ApiError) as exc:
        move_node(admin, root, child.id)

    assert exc.value.status_code == 400
    assert '自身或子节点' in exc.value.message


def test_move_cannot_exceed_depth_limit(db_session, make_user):
    """移动后整棵子树最深节点不能超过 5 层。"""
    admin = make_user('admin', role='admin')
    parent = None
    for index in range(4):
        parent = create_node(admin, parent.id if parent else None, 'category', f'L{index}')
    deep_root = create_node(admin, None, 'category', '深根')
    deep_child = create_node(admin, deep_root.id, 'category', '深层')

    with pytest.raises(ApiError) as exc:
        move_node(admin, deep_root, parent.id)

    assert exc.value.status_code == 409
    assert '5 层' in exc.value.message


def test_soft_delete_marks_whole_subtree_with_one_batch(db_session, make_user):
    """删除分类时整棵子树使用同一个 delete_batch_id。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '根')
    child = create_node(admin, root.id, 'category', '子')
    document = create_node(admin, child.id, 'document', '报告.docx')

    batch_id, count = soft_delete_subtree(admin, root)
    db_session.expire_all()

    assert count == 3
    assert {root.delete_batch_id, child.delete_batch_id, document.delete_batch_id} == {batch_id}
    assert all(item.deleted_at is not None for item in (root, child, document))


def test_rename_checks_sibling_conflict(db_session, make_user):
    """重命名分类时校验同级重名。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '根')
    first = create_node(admin, root.id, 'category', 'A')
    create_node(admin, root.id, 'category', 'B')

    with pytest.raises(ApiError) as exc:
        rename_node(admin, first, 'B')

    assert exc.value.status_code == 409
    assert '已存在' in exc.value.message


def test_build_tree_hides_confidential_and_stubs_restricted(
    db_session, make_user
):
    """保密节点对无权限用户完全隐藏，普通无权限节点只暴露名称与类型。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    visible = create_node(admin, None, 'category', '公开分类')
    restricted = create_node(admin, None, 'category', '受限分类')
    create_node(admin, restricted.id, 'document', '内部文档.docx')
    create_node(admin, None, 'category', '保密分类', is_confidential=True)

    tree = build_tree(user)

    names = [item['name'] for item in tree]
    assert '公开分类' in names
    assert '受限分类' in names
    assert '保密分类' not in names
    restricted_item = next(item for item in tree if item['name'] == '受限分类')
    assert restricted_item['permission'] is None
    assert restricted_item['restricted'] is True
    assert restricted_item['children'] == []


def test_build_tree_includes_children_when_granted(db_session, make_user):
    """获得父分类 view 后，可以完整看到子树。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    root = create_node(admin, None, 'category', '项目')
    child = create_node(admin, root.id, 'category', '子项目')
    grant(db_session, root, user.id, 'view')

    tree = build_tree(user)
    root_item = next(item for item in tree if item['id'] == root.id)
    child_item = next(item for item in root_item['children'] if item['id'] == child.id)

    assert root_item['permission'] == 'view'
    assert child_item['permission'] == 'view'
    assert child_item['restricted'] is False


def test_confidential_ancestor_hides_granted_grandchild(
    db_session, make_user
):
    """祖先保密时，即使单独授权孙节点也不放行。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    secret = create_node(admin, None, 'category', '保密根', is_confidential=True)
    middle = create_node(admin, secret.id, 'category', '中间层')
    leaf = create_node(admin, middle.id, 'document', '内部文档.docx')
    grant(db_session, leaf, user.id, 'view')

    tree = build_tree(user)

    assert tree == []
    assert effective_permission(user, leaf) == 'view'
