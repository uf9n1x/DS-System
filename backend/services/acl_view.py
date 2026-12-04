"""授权面板与继承解释。"""

from ..errors import ApiError
from ..extensions import db
from ..models.acl import NodeAcl
from ..models.node import Node
from ..models.user import User
from ..models.user_group import UserGroup
from .acl import (
    PERMISSION_LEVELS,
    ancestor_ids_from_path,
    assert_node_visible,
    effective_permission,
    effective_permission_map,
    group_ids_for,
    is_hidden_by_confidential,
    max_permission,
    permission_at_least,
)


def _node_chain(node):
    """返回从根到当前节点的节点列表，跳过已缺失节点。"""
    ids = ancestor_ids_from_path(node.path)
    if not ids:
        return []
    nodes = Node.query.filter(Node.id.in_(ids)).all()
    mapping = {item.id: item for item in nodes}
    return [mapping[item] for item in ids if item in mapping]


def explain_permission(user, node):
    """
    解释某个用户对节点的有效权限来源。

    Args:
        user: 用户对象。
        node: 目标节点。

    Returns:
        dict: 有效权限、来源节点与逐级链路。
    """
    if user.role == 'admin':
        return {
            'effective': 'manage',
            'implicit': True,
            'source_node_id': None,
            'chain': [],
        }

    group_ids = group_ids_for(user.id)
    group_names = {
        group.id: group.name
        for group in UserGroup.query.filter(UserGroup.id.in_(group_ids)).all()
    } if group_ids else {}

    chain = []
    effective = None
    source_node_id = None
    for item in _node_chain(node):
        rows = NodeAcl.query.filter_by(node_id=item.id).all()
        rows = [
            row for row in rows
            if (row.principal_type == 'user' and row.principal_id == user.id)
            or (row.principal_type == 'group' and row.principal_id in group_ids)
        ]
        strongest = max_permission(*(row.permission for row in rows))
        entry = {
            'node_id': item.id,
            'node_name': item.name,
            'permission': strongest,
            'source': None,
            'group_name': None,
        }
        if rows:
            chosen = max(rows, key=lambda row: PERMISSION_LEVELS[row.permission])
            entry['source'] = chosen.principal_type
            if chosen.principal_type == 'group':
                entry['group_name'] = group_names.get(chosen.principal_id)
        chain.append(entry)
        if strongest is not None:
            combined = max_permission(effective, strongest)
            if combined != effective:
                effective = combined
                source_node_id = item.id

    return {
        'effective': effective,
        'implicit': False,
        'source_node_id': source_node_id,
        'chain': chain,
    }


def _principal_name(principal_type, principal_id):
    """返回授权主体的显示名。"""
    if principal_type == 'user':
        user = db.session.get(User, principal_id)
        return user.username if user else None
    group = db.session.get(UserGroup, principal_id)
    return group.name if group else None


def acl_panel(user, node):
    """
    返回授权面板数据：直接授权、继承授权与可授范围。

    Args:
        user: 当前用户。
        node: 目标节点。

    Returns:
        dict: 面板结构。
    """
    permission = assert_node_visible(user, node, 'manage')

    direct_rows = NodeAcl.query.filter_by(node_id=node.id).order_by(
        NodeAcl.id.asc()
    ).all()
    direct = [{
        'id': row.id,
        'principal_type': row.principal_type,
        'principal_id': row.principal_id,
        'principal_name': _principal_name(row.principal_type, row.principal_id),
        'permission': row.permission,
        'granted_by': row.granted_by,
    } for row in direct_rows]

    inherited = []
    for item in _node_chain(node)[:-1]:
        rows = NodeAcl.query.filter_by(node_id=item.id).order_by(
            NodeAcl.id.asc()
        ).all()
        strongest = max_permission(*(row.permission for row in rows))
        if strongest is None:
            continue
        inherited.append({
            'node_id': item.id,
            'node_name': item.name,
            'permission': strongest,
            'entries': [{
                'principal_type': row.principal_type,
                'principal_id': row.principal_id,
                'principal_name': _principal_name(
                    row.principal_type, row.principal_id
                ),
                'permission': row.permission,
            } for row in rows],
        })

    grantable = [
        level for level in ('view', 'edit', 'manage')
        if permission_at_least(permission, level)
    ]
    return {
        'node_id': node.id,
        'node_name': node.name,
        'permission': permission,
        'direct': direct,
        'inherited': inherited,
        'grantable': grantable,
    }


def grant_principals(user, node):
    """
    返回可授权主体精简列表，供 manage 用户在授权面板选择。

    Args:
        user: 当前用户。
        node: 目标节点。

    Returns:
        dict: users 与 groups，均只含 id 与 name。
    """
    assert_node_visible(user, node, 'manage')
    users = User.query.order_by(User.id.asc()).all()
    groups = UserGroup.query.order_by(UserGroup.id.asc()).all()
    return {
        'users': [
            {'id': item.id, 'name': item.username}
            for item in users
        ],
        'groups': [
            {'id': item.id, 'name': item.name}
            for item in groups
        ],
    }


def restricted_nodes(user):
    """
    列出当前用户无权限、非保密的节点。

    Args:
        user: 当前用户。

    Returns:
        list[dict]: 受限节点列表。
    """
    nodes = Node.query.filter(Node.deleted_at.is_(None)).order_by(
        Node.depth.asc(), Node.sort_order.asc()
    ).all()
    permissions = effective_permission_map(user, nodes)
    return [
        {
            'id': node.id,
            'parent_id': node.parent_id,
            'node_type': node.node_type,
            'name': node.name,
            'restricted': True,
        }
        for node in nodes
        if permissions.get(node.id) is None
        and not is_hidden_by_confidential(node)
    ]
