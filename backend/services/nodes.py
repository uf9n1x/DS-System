"""节点树领域服务：创建、重命名、移动、软删除与树裁剪。"""

import uuid
from datetime import datetime

from sqlalchemy import func, or_

from ..errors import ApiError
from ..extensions import db
from ..models.node import NODE_CATEGORY, NODE_DOCUMENT, NODE_TABLE, Node
from .acl import (
    effective_permission,
    effective_permission_map,
    permission_at_least,
)
from .document_files import ALLOWED_EXTENSIONS, extension_of

MAX_DEPTH = 5
MAX_CHILDREN = 200


def _normalize_name(name):
    """校验并返回去掉首尾空白的节点名称。"""
    name = (name or '').strip()
    if not name:
        raise ApiError('名称不能为空')
    if len(name) > 255:
        raise ApiError('名称不能超过 255 个字符')
    return name


def _siblings(parent_id):
    """返回指定父节点下未删除的兄弟节点查询。"""
    query = Node.query.filter(Node.deleted_at.is_(None))
    if parent_id is None:
        return query.filter(Node.parent_id.is_(None))
    return query.filter(Node.parent_id == parent_id)


def _check_name_conflict(parent_id, node_type, name, exclude_id=None):
    """校验同级分类名与全库资料表名冲突。"""
    query = _siblings(parent_id)
    if exclude_id is not None:
        query = query.filter(Node.id != exclude_id)
    if node_type == NODE_CATEGORY:
        if query.filter(Node.node_type == NODE_CATEGORY, Node.name == name).first():
            raise ApiError('同级分类名称已存在', 409)
    elif node_type == NODE_TABLE:
        conflict = Node.query.filter(
            Node.node_type == NODE_TABLE,
            Node.name == name,
            Node.deleted_at.is_(None),
        )
        if exclude_id is not None:
            conflict = conflict.filter(Node.id != exclude_id)
        if conflict.first():
            raise ApiError('资料表显示名已存在', 409)


def _next_sort_order(parent_id):
    """返回指定父节点下新节点的排序号。"""
    current = _siblings(parent_id).with_entities(func.max(Node.sort_order)).scalar()
    return (current if current is not None else -1) + 1


def get_node(node_id, include_deleted=False):
    """
    按主键取节点。

    Args:
        node_id: 节点主键。
        include_deleted: 是否允许返回已软删除节点。

    Returns:
        Node: 节点对象。
    """
    node = db.session.get(Node, node_id)
    if node is None or (node.deleted_at is not None and not include_deleted):
        raise ApiError('节点不存在', 404)
    return node


def create_node(user, parent_id, node_type, name, is_confidential=False):
    """
    创建节点并维护物化路径。

    Args:
        user: 操作人。
        parent_id: 父节点 ID，根节点为 None。
        node_type: category/table/document。
        name: 显示名称。
        is_confidential: 是否保密。

    Returns:
        Node: 已写入并补齐 path 的节点。
    """
    if node_type not in (NODE_CATEGORY, NODE_TABLE, NODE_DOCUMENT):
        raise ApiError('节点类型不合法')
    name = _normalize_name(name)

    parent = None
    if parent_id is None:
        if user.role != 'admin':
            raise ApiError('只有管理员可以创建根分类', 403)
        depth = 1
    else:
        parent = get_node(parent_id)
        if parent.node_type != NODE_CATEGORY:
            raise ApiError('只有分类可以包含子节点')
        if not permission_at_least(effective_permission(user, parent), 'manage'):
            raise ApiError('没有在该分类下创建内容的权限', 403)
        depth = parent.depth + 1

    if depth > MAX_DEPTH:
        raise ApiError(f'最多支持 {MAX_DEPTH} 层分类')
    if _siblings(parent_id).count() >= MAX_CHILDREN:
        raise ApiError(f'同一分类下最多 {MAX_CHILDREN} 个子节点', 409)
    _check_name_conflict(parent_id, node_type, name)

    node = Node(
        parent_id=parent_id,
        node_type=node_type,
        name=name,
        path='',
        depth=depth,
        sort_order=_next_sort_order(parent_id),
        is_confidential=is_confidential,
        created_by=user.id,
        updated_by=user.id,
    )
    db.session.add(node)
    db.session.flush()
    node.path = f"{parent.path if parent else '/'}{node.id}/"
    db.session.flush()
    return node


def rename_node(user, node, name):
    """
    重命名节点。

    Args:
        user: 操作人。
        node: 目标节点。
        name: 新名称。

    Returns:
        str: 旧名称，供审计记录。
    """
    if not permission_at_least(effective_permission(user, node), 'manage'):
        raise ApiError('没有重命名该节点的权限', 403)
    return apply_node_name(user, node, name)


def apply_node_name(user, node, name):
    """
    在调用方已完成权限校验后，按同级重名规则直接更新节点名称。

    Args:
        user: 操作人。
        node: 目标节点。
        name: 新名称。

    Returns:
        str: 旧名称，供审计记录。
    """
    name = _normalize_name(name)
    _check_name_conflict(node.parent_id, node.node_type, name, exclude_id=node.id)
    old_name = node.name
    node.name = name
    node.updated_by = user.id
    db.session.flush()
    return old_name


def move_node(user, node, new_parent_id, new_sort_order=None):
    """
    移动节点并同步整棵子树的 path 与 depth。

    Args:
        user: 操作人。
        node: 目标节点。
        new_parent_id: 新父节点 ID，None 表示移到根层。
        new_sort_order: 可选的新排序号。

    Returns:
        Node: 移动后的节点。
    """
    if not permission_at_least(effective_permission(user, node), 'manage'):
        raise ApiError('没有移动该节点的权限', 403)

    new_parent = None
    if new_parent_id is not None:
        new_parent = get_node(new_parent_id)
        if new_parent.node_type != NODE_CATEGORY:
            raise ApiError('只能移动到分类下')
        if not permission_at_least(effective_permission(user, new_parent), 'manage'):
            raise ApiError('没有在目标分类下管理的权限', 403)
        if new_parent.path.startswith(node.path):
            raise ApiError('不能把节点移动到自身或子节点下')
    elif user.role != 'admin':
        raise ApiError('只有管理员可以移动到根目录', 403)

    subtree = Node.query.filter(
        or_(Node.id == node.id, Node.path.like(f'{node.path}%'))
    ).all()
    new_depth = 1 if new_parent is None else new_parent.depth + 1
    delta = new_depth - node.depth
    max_depth = max(item.depth for item in subtree)
    if max_depth + delta > MAX_DEPTH:
        raise ApiError(f'移动后超过 {MAX_DEPTH} 层限制', 409)

    if new_parent_id != node.parent_id:
        sibling_count = (
            _siblings(new_parent_id).filter(Node.id != node.id).count()
        )
        if sibling_count >= MAX_CHILDREN:
            raise ApiError(f'目标分类下最多 {MAX_CHILDREN} 个子节点', 409)
        _check_name_conflict(
            new_parent_id, node.node_type, node.name, exclude_id=node.id
        )

    old_path = node.path
    new_prefix = f"{new_parent.path if new_parent else '/'}{node.id}/"
    for item in subtree:
        item.path = new_prefix + item.path[len(old_path):]
        item.depth = item.depth + delta
        item.updated_by = user.id
    node.parent_id = new_parent_id
    node.sort_order = (
        _next_sort_order(new_parent_id)
        if new_sort_order is None
        else int(new_sort_order)
    )
    db.session.flush()
    return node


def soft_delete_subtree(user, node):
    """
    软删除节点及其整棵子树，使用同一批次号。

    Args:
        user: 操作人。
        node: 子树根节点。

    Returns:
        tuple[str, int]: 删除批次号与被删除节点数。
    """
    if not permission_at_least(effective_permission(user, node), 'manage'):
        raise ApiError('没有删除该节点的权限', 403)

    batch_id = uuid.uuid4().hex
    now = datetime.now()
    subtree = Node.query.filter(
        Node.deleted_at.is_(None),
        or_(Node.id == node.id, Node.path.like(f'{node.path}%')),
    ).all()
    for item in subtree:
        item.deleted_at = now
        item.delete_batch_id = batch_id
        item.updated_by = user.id
    db.session.flush()
    return batch_id, len(subtree)


def _payload(node, permission, restricted=False, display_meta=None):
    """把节点序列化为前端结构。"""
    payload = {
        'id': node.id,
        'parent_id': node.parent_id,
        'node_type': node.node_type,
        'name': node.name,
        'depth': node.depth,
        'sort_order': node.sort_order,
        'is_confidential': node.is_confidential,
        'permission': permission,
        'restricted': restricted,
        'children': [],
    }
    if not restricted:
        payload['created_at'] = node.created_at.isoformat() if node.created_at else None
        payload['updated_at'] = node.updated_at.isoformat() if node.updated_at else None
        if display_meta:
            payload.update(display_meta)
    return payload


def node_detail_ids(nodes):
    """
    批量查询表节点与文档节点对应的业务主键。

    Args:
        nodes: 当前树的 Node 列表。

    Returns:
        tuple[dict[int, int], dict[int, int]]: 节点 ID 到表 ID、节点 ID 到文档 ID。
    """
    from ..models.document import Document
    from ..models.table_meta import TableMeta

    node_ids = [item.id for item in nodes]
    if not node_ids:
        return {}, {}
    table_map = dict(
        db.session.query(TableMeta.node_id, TableMeta.id)
        .filter(TableMeta.node_id.in_(node_ids))
        .all()
    )
    document_map = dict(
        db.session.query(Document.node_id, Document.id)
        .filter(Document.node_id.in_(node_ids))
        .all()
    )
    return table_map, document_map


def node_display_meta(nodes):
    """
    批量构造节点展示元数据，避免按节点逐个查库。

    Args:
        nodes: 需要展示的 Node 列表。

    Returns:
        dict[int, dict]: 节点 ID 到展示字段的映射。文档节点包含
        filename/extension/file_kind/document_id，资料表节点包含
        field_count/row_count/table_id。分类节点的 child_count 由调用方
        按实际可见子节点数补充。
    """
    from ..models.document import Document, DocumentVersion
    from ..models.table_meta import TableField, TableMeta

    node_ids = [item.id for item in nodes]
    if not node_ids:
        return {}

    result = {}

    # 一次外连接取文档当前版本的原始文件名：无版本的旧文档仍要保留 document_id
    document_rows = (
        db.session.query(
            Document.node_id,
            Document.id,
            DocumentVersion.filename,
        )
        .outerjoin(
            DocumentVersion,
            Document.current_version_id == DocumentVersion.id,
        )
        .filter(Document.node_id.in_(node_ids))
        .all()
    )
    for node_id, document_id, filename in document_rows:
        result[node_id] = {
            'document_id': document_id,
        }
        if filename:
            extension = extension_of(filename)
            result[node_id].update({
                'filename': filename,
                'extension': extension,
                'file_kind': ALLOWED_EXTENSIONS.get(extension, 'attachment'),
            })

    # 一次取表元数据，再一次按表批量统计未删除字段数
    table_rows = (
        db.session.query(TableMeta.node_id, TableMeta.id, TableMeta.row_count)
        .filter(TableMeta.node_id.in_(node_ids))
        .all()
    )
    table_ids = [row[1] for row in table_rows]
    field_counts = {}
    if table_ids:
        field_counts = dict(
            db.session.query(
                TableField.table_meta_id,
                func.count(TableField.id),
            )
            .filter(
                TableField.table_meta_id.in_(table_ids),
                TableField.is_deleted.is_(False),
            )
            .group_by(TableField.table_meta_id)
            .all()
        )
    for node_id, table_id, row_count in table_rows:
        result[node_id] = {
            'field_count': int(field_counts.get(table_id, 0)),
            'row_count': int(row_count or 0),
            'table_id': table_id,
        }

    return result


def confidential_ancestor_ids(nodes, user=None):
    """
    批量找出节点集合中「保密祖先不可见」的节点 ID。

    口径（阶段十二 D-1 定稿，2026-12-06）：保密节点按**有效权限**判定 ——
    用户对某个保密祖先或其任一上层祖先拥有 view，即可看穿该保密节点；
    只有整条祖先链都没有 view 时，才把这个保密祖先视为不可见，进而
    其子树全部隐藏。

    传入 `user=None` 时退化为保守判定（任一保密祖先即隐藏），仅供
    没有用户上下文的内部调用使用。

    Args:
        nodes: 需要判断的 Node 列表。
        user: 当前用户；给出时按有效权限判定。

    Returns:
        set[int]: 祖先链（含自身）存在不可见保密节点的节点 ID 集合。
    """
    from .acl import (
        ancestor_ids_from_path,
        direct_permission_map,
        group_ids_for,
        max_permission,
        permission_at_least,
    )

    lookup = set()
    chains = {}
    for item in nodes:
        ids = ancestor_ids_from_path(item.path)
        chains[item.id] = ids
        lookup.update(ids)
    if not lookup:
        return set()

    confidential = {
        row[0]
        for row in db.session.query(Node.id)
        .filter(Node.id.in_(lookup), Node.is_confidential.is_(True))
        .all()
    }
    if not confidential:
        return set()

    if user is None:
        hidden = set()
        for item in nodes:
            if confidential.intersection(chains[item.id]):
                hidden.add(item.id)
        return hidden

    # 一次性读取祖先链上的直接授权，避免逐节点 N+1
    direct = direct_permission_map(
        user.id, group_ids_for(user.id), sorted(lookup)
    )
    # 逐保密祖先算一次有效权限，缓存复用
    visible_secret = {}
    for secret_id in confidential:
        ids = chains.get(secret_id)
        if ids is None:
            ids = next(
                (chain for chain in chains.values() if secret_id in chain), None
            )
        if not ids:
            visible_secret[secret_id] = False
            continue
        position = ids.index(secret_id)
        permission = max_permission(
            *(direct.get(item) for item in ids[:position + 1])
        )
        visible_secret[secret_id] = permission_at_least(permission, 'view')

    hidden = set()
    for item in nodes:
        secret_ancestors = confidential.intersection(chains[item.id])
        if any(not visible_secret.get(sid, False) for sid in secret_ancestors):
            hidden.add(item.id)
    return hidden


def build_tree(user, root_id=None):
    """
    按当前用户权限裁剪节点树。

    Args:
        user: 当前用户。
        root_id: 可选，只返回该节点子树。

    Returns:
        list[dict]: 嵌套树结构。
    """
    query = Node.query.filter(Node.deleted_at.is_(None))
    root = None
    if root_id is not None:
        root = get_node(root_id)
        query = query.filter(Node.path.like(f'{root.path}%'))
    nodes = query.order_by(
        Node.depth.asc(), Node.sort_order.asc(), Node.id.asc()
    ).all()
    permissions = effective_permission_map(user, nodes)
    hidden_ids = confidential_ancestor_ids(nodes, user)
    display_meta = node_display_meta(nodes)

    by_parent = {}
    for item in nodes:
        by_parent.setdefault(item.parent_id, []).append(item)

    def build(item):
        """递归构建单个节点及其可见子节点。"""
        permission = permissions.get(item.id)
        if permission is None and item.id in hidden_ids:
            return None
        if permission is None:
            return _payload(item, None, restricted=True)
        children = []
        for child in by_parent.get(item.id, []):
            child_payload = build(child)
            if child_payload is not None:
                children.append(child_payload)
        payload = _payload(
            item, permission, display_meta=display_meta.get(item.id)
        )
        if item.node_type == NODE_CATEGORY:
            # 复用本次裁剪后的可见子节点数组，避免 COUNT(*) 泄漏保密节点
            payload['child_count'] = len(children)
        payload['children'] = children
        return payload

    roots = [root] if root is not None else by_parent.get(None, [])
    result = [build(item) for item in roots]
    return [item for item in result if item is not None]


def serialize_node(node, permission, restricted=False, display_meta=None,
                   detail_ids=None):
    """
    对外暴露的节点序列化函数。

    Args:
        node: Node 对象。
        permission: 当前用户对该节点的有效权限。
        restricted: 是否只暴露名称与类型。
        display_meta: 可选的展示元数据；受限节点会被忽略。
        detail_ids: 可选的 (table_id, document_id)；批量调用时传入以避免
            逐节点查库，单节点调用时由函数自行查询。

    Returns:
        dict: 前端可用的节点结构。
    """
    payload = _payload(node, permission, restricted, display_meta)
    if not restricted:
        if detail_ids is None:
            table_map, document_map = node_detail_ids([node])
            table_id = table_map.get(node.id)
            document_id = document_map.get(node.id)
        else:
            table_id, document_id = detail_ids
        if table_id is not None:
            payload['table_id'] = table_id
        if document_id is not None:
            payload['document_id'] = document_id
    return payload
