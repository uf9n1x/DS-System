"""授权面板与继承解释。"""

from ..errors import ApiError
from ..utils.params import parse_positive_int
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


def grant_principals(user, node, q=None, page=1, page_size=20):
    """
    返回可授权主体精简列表，供 manage 用户在授权面板选择。

    收敛口径（阶段十二 Task7 / P11-012 / D-3）：
    - 用户只返回 `status='active'`，且排除调用者自己（自授权无意义，
      且会让"谁授的权"审计失真）；
    - 支持 `q` 模糊匹配用户名/组名，避免一次性把全库用户推给前端；
    - 支持分页，默认 20、上限 100，超限返回 400（与 Task4 口径一致）。

    Args:
        user: 当前用户。
        node: 目标节点。
        q: 关键词，按用户名/组名模糊匹配（大小写不敏感）。
        page: 页码，从 1 开始。
        page_size: 每页条数。

    Returns:
        dict: users / groups / total / page / page_size。
    """
    assert_node_visible(user, node, 'manage')
    page = parse_positive_int(page, 'page')
    page_size = parse_positive_int(
        page_size, 'page_size', 20, 100, strict_max=True
    )

    user_query = User.query.filter(
        User.status == 'active', User.id != user.id
    )
    group_query = UserGroup.query
    keyword = (q or '').strip()
    if keyword:
        like = f'%{keyword}%'
        user_query = user_query.filter(User.username.like(like))
        group_query = group_query.filter(UserGroup.name.like(like))

    total = user_query.count()
    users = (
        user_query.order_by(User.username.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    groups = group_query.order_by(UserGroup.name.asc()).limit(page_size).all()
    return {
        'users': [
            {'id': item.id, 'name': item.username, 'status': item.status}
            for item in users
        ],
        'groups': [
            {'id': item.id, 'name': item.name}
            for item in groups
        ],
        'total': total,
        'page': page,
        'page_size': page_size,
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
