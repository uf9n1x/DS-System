"""节点 ACL 有效权限计算。"""

from sqlalchemy import and_, or_

from ..errors import ApiError
from ..extensions import db
from ..models.acl import NodeAcl
from ..models.node import Node
from ..models.user_group import UserGroupMember

PERMISSION_LEVELS = {'view': 1, 'edit': 2, 'manage': 3}


def max_permission(*permissions):
    """
    返回若干个权限中最强的一档。

    Args:
        permissions: 权限字符串，允许 None。

    Returns:
        str | None: 最强权限，全部为空时返回 None。
    """
    valid = [item for item in permissions if item in PERMISSION_LEVELS]
    if not valid:
        return None
    return max(valid, key=lambda item: PERMISSION_LEVELS[item])


def permission_at_least(actual, required):
    """
    判断实际权限是否达到要求。

    Args:
        actual: 实际权限，允许 None。
        required: 要求权限。

    Returns:
        bool: 实际权限强于或等于要求时返回 True。
    """
    if actual not in PERMISSION_LEVELS or required not in PERMISSION_LEVELS:
        return False
    return PERMISSION_LEVELS[actual] >= PERMISSION_LEVELS[required]


def ancestor_ids_from_path(path):
    """
    从物化路径解析祖先节点 ID（含自身）。

    Args:
        path: 形如 /1/5/9/ 的路径。

    Returns:
        list[int]: 从根到自身的节点 ID 列表。
    """
    return [int(item) for item in (path or '').strip('/').split('/') if item]


def group_ids_for(user_id):
    """
    查询用户所属的全部组 ID。

    Args:
        user_id: 用户主键。

    Returns:
        set[int]: 组 ID 集合。
    """
    rows = (
        db.session.query(UserGroupMember.group_id)
        .filter(UserGroupMember.user_id == user_id)
        .all()
    )
    return {row[0] for row in rows}


def is_hidden_by_confidential(node):
    """
    判断节点是否因自身或任一祖先保密而对无权限用户隐藏。

    Args:
        node: Node 对象。

    Returns:
        bool: 自身或祖先中存在保密节点时返回 True。
    """
    ids = ancestor_ids_from_path(node.path)
    if not ids:
        return bool(node.is_confidential)
    found = (
        db.session.query(Node.id)
        .filter(Node.id.in_(ids), Node.is_confidential.is_(True))
        .first()
    )
    return found is not None


def direct_permission_map(user_id, group_ids, node_ids):
    """
    批量读取用户与用户组在指定节点上的直接授权。

    Args:
        user_id: 用户主键。
        group_ids: 用户所属组 ID 集合。
        node_ids: 需要查询的节点 ID 集合。

    Returns:
        dict[int, str]: 节点 ID 到最强直接权限的映射。
    """
    node_ids = set(node_ids or [])
    if not node_ids:
        return {}

    principal_filters = [
        and_(NodeAcl.principal_type == 'user', NodeAcl.principal_id == user_id)
    ]
    principal_filters.extend(
        and_(NodeAcl.principal_type == 'group', NodeAcl.principal_id == group_id)
        for group_id in (group_ids or [])
    )
    rows = (
        db.session.query(NodeAcl.node_id, NodeAcl.permission)
        .filter(
            NodeAcl.node_id.in_(list(node_ids)),
            or_(*principal_filters),
        )
        .all()
    )
    result = {}
    for node_id, permission in rows:
        result[node_id] = max_permission(result.get(node_id), permission)
    return result


def effective_permission(user, node, include_deleted=False):
    """
    计算用户对单个节点的有效权限。

    Args:
        user: User 对象。
        node: Node 对象。
        include_deleted: 是否把已删除节点也计入。

    Returns:
        str | None: 有效权限；无权限返回 None。
    """
    if user is None or node is None:
        return None
    if user.role == 'admin':
        return 'manage'
    if node.deleted_at is not None and not include_deleted:
        return None

    node_ids = ancestor_ids_from_path(node.path)
    direct = direct_permission_map(user.id, group_ids_for(user.id), node_ids)
    return max_permission(*(direct.get(node_id) for node_id in node_ids))


def effective_permission_map(user, nodes, include_deleted=False):
    """
    批量计算多个节点的有效权限。

    Args:
        user: User 对象。
        nodes: Node 列表。
        include_deleted: 是否把已删除节点也计入。

    Returns:
        dict[int, str | None]: 节点 ID 到有效权限的映射。
    """
    nodes = [node for node in nodes if node is not None]
    if not nodes:
        return {}
    if user.role == 'admin':
        return {node.id: 'manage' for node in nodes}

    lookup_ids = set()
    for node in nodes:
        lookup_ids.update(ancestor_ids_from_path(node.path))
    direct = direct_permission_map(user.id, group_ids_for(user.id), lookup_ids)

    result = {}
    for node in nodes:
        if node.deleted_at is not None and not include_deleted:
            result[node.id] = None
            continue
        ids = ancestor_ids_from_path(node.path)
        result[node.id] = max_permission(*(direct.get(node_id) for node_id in ids))
    return result


def _effective_permission_in_chain(direct, ids, node_id):
    """
    在已批量读取的直接授权上，计算链中某节点的有效权限。

    口径：有效权限 = 该节点自身祖先链（含自身）上直接授权的最大值，
    与 `effective_permission` 的“只增不减继承”一致。

    Args:
        direct: 节点 ID 到直接权限的映射，覆盖 ids 全部节点。
        ids: 从根到目标节点的节点 ID 链。
        node_id: 需要计算的节点 ID，必须出现在 ids 中。

    Returns:
        str | None: 有效权限；链上无任何授权时返回 None。
    """
    if node_id not in ids:
        return None
    position = ids.index(node_id)
    return max_permission(*(direct.get(item) for item in ids[:position + 1]))


def confidential_visible_ancestors(user, node):
    """
    返回节点祖先链（含自身）中用户没有 view 权限的保密节点 ID。

    判定口径（阶段十二 D-1 定稿，2026-12-06）：保密节点按**有效权限**判定，
    即用户对该保密节点或其任一祖先拥有 view 即可见；只有整条祖先链都没有
    view 时才返回该保密节点 ID。不能退化为“只看该节点的直接授权”，否则会
    误伤“从外层非保密分类继承 view”的合法用户。

    Args:
        user: 当前用户。
        node: 目标节点。

    Returns:
        set[int]: 无权限的保密祖先 ID 集合；全部可见时为空集合。
    """
    if user is None or node is None:
        return set()
    ids = ancestor_ids_from_path(node.path)
    if not ids:
        return set()
    confidential_ids = {
        row[0]
        for row in db.session.query(Node.id)
        .filter(Node.id.in_(ids), Node.is_confidential.is_(True))
        .all()
    }
    if not confidential_ids:
        return set()
    direct = direct_permission_map(user.id, group_ids_for(user.id), ids)
    hidden = set()
    for node_id in confidential_ids:
        permission = _effective_permission_in_chain(direct, ids, node_id)
        if not permission_at_least(permission, 'view'):
            hidden.add(node_id)
    return hidden


def assert_node_visible(user, node, required='view', include_deleted=False,
                        missing_message='节点不存在'):
    """
    统一节点可见性门控：管理员放行，非管理员先判保密祖先再判有效权限。

    Args:
        user: 当前用户。
        node: 目标节点。
        required: 要求的最低权限。
        include_deleted: 是否允许访问已软删除节点。
        missing_message: 因保密隐藏时返回的 404 文案。

    Returns:
        str: 当前用户对该节点的有效权限。

    Raises:
        ApiError: 节点不存在返回 404；保密祖先不可见返回 404；
            无权限返回 403；权限不足返回 403。
    """
    if node is None or (node.deleted_at is not None and not include_deleted):
        raise ApiError(missing_message, 404)
    if user is not None and user.role == 'admin':
        return 'manage'
    if user is None:
        raise ApiError(missing_message, 404)
    if confidential_visible_ancestors(user, node):
        raise ApiError(missing_message, 404)
    permission = effective_permission(user, node, include_deleted=include_deleted)
    if permission is None:
        raise ApiError('没有访问该节点的权限', 403)
    if not permission_at_least(permission, required):
        raise ApiError('没有执行该操作的权限', 403)
    return permission
