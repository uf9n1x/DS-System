"""回收站：软删除批次查询、恢复与彻底删除。"""

from datetime import datetime, timedelta

from flask import current_app

from ..errors import ApiError
from ..extensions import db
from ..models.acl import NodeAcl
from ..models.node import Node
from .acl import assert_node_visible, effective_permission, permission_at_least
from ..utils.params import parse_positive_int

PURGE_HANDLERS = {}
PLACEHOLDER_NODE_TYPES = set()


def register_purge_handler(node_type, handler):
    """
    注册某类节点的物理清理逻辑。

    Args:
        node_type: category/table/document。
        handler: 接收 Node 列表的可调用对象。
    """
    PURGE_HANDLERS[node_type] = handler
    PLACEHOLDER_NODE_TYPES.discard(node_type)


def _category_purge_handler(nodes):
    """分类没有额外物理资源需要清理。"""
    return None


register_purge_handler('category', _category_purge_handler)


def _table_exists(name):
    """检查当前数据库是否已存在指定表。"""
    from sqlalchemy import inspect

    return name in inspect(db.engine).get_table_names()


def _placeholder_handler(node_type, marker_table, description):
    """
    生成第一阶段占位清理器。

    说明：资料表与文档模块分别由第二、第三阶段接管。占位器只在对应
    元数据表尚不存在时放行；一旦模块落地（元数据表已建），占位器立即
    拒绝清理，避免物理删除节点却漏删文件或物理表。

    Args:
        node_type: 节点类型标识。
        marker_table: 用于判断模块是否落地的元数据表名。
        description: 中文模块名称，用于报错提示。

    Returns:
        function: 接收 Node 列表的清理函数。
    """

    def handler(nodes):
        """模块未落地时放行，模块落地后强制要求注册真实处理器。"""
        if _table_exists(marker_table):
            raise ApiError(
                f'{description}模块已启用，但物理清理处理器尚未注册，'
                '请先加载对应模块',
                409,
            )
        current_app.logger.warning(
            '回收站使用占位清理器：node_type=%s, 节点数=%s',
            node_type,
            len(nodes),
        )
        return None

    return handler


register_purge_handler(
    'table',
    _placeholder_handler('table', 'table_meta', '资料表'),
)
register_purge_handler(
    'document',
    _placeholder_handler('document', 'documents', '文档'),
)
PLACEHOLDER_NODE_TYPES.update({'table', 'document'})


def _batch_nodes(batch_id):
    """读取一个删除批次内的全部节点，按层级升序。"""
    nodes = (
        Node.query.filter_by(delete_batch_id=batch_id)
        .order_by(Node.depth.asc(), Node.id.asc())
        .all()
    )
    if not nodes:
        raise ApiError('回收站条目不存在', 404)
    return nodes


def _roots(nodes):
    """返回批次内父节点不在本批次的根节点。"""
    ids = {node.id for node in nodes}
    return [node for node in nodes if node.parent_id not in ids]


def _batch_permission(user, nodes):
    """
    计算用户对该批次的可见性结论。

    语义（阶段十二 Task4 定稿）：
    - admin：放行；
    - 任一保密祖先不可见 → `hidden`（调用方返回 404，不泄露存在性）；
    - 可见但无 manage → `forbidden`（返回 403）；
    - 有 manage → `allowed`。

    Args:
        user: 当前用户。
        nodes: 批次内节点。

    Returns:
        str: 'allowed' / 'forbidden' / 'hidden'。

    Raises:
        ApiError: 批次为空时抛 404（由调用方 `_batch_nodes` 保证，不会到这里）。
    """
    if user.role == 'admin':
        return 'allowed'
    seen_forbidden = False
    for root in _roots(nodes):
        try:
            assert_node_visible(
                user, root, 'manage', include_deleted=True,
                missing_message='回收站条目不存在',
            )
        except ApiError as error:
            if error.status_code == 404:
                continue
            seen_forbidden = True
        else:
            return 'allowed'
    return 'forbidden' if seen_forbidden else 'hidden'


def _require_batch_manage(user, nodes):
    """
    校验用户对批次根节点具备 manage 权限。

    Args:
        user: 当前用户。
        nodes: 批次内节点。

    Raises:
        ApiError: 保密不可见 → 404；可见但权限不足 → 403。
    """
    verdict = _batch_permission(user, nodes)
    if verdict == 'allowed':
        return
    if verdict == 'hidden':
        raise ApiError('回收站条目不存在', 404)
    raise ApiError('没有权限操作该回收站条目', 403)


def list_recycle_batches(user, page=1, page_size=20):
    """
    分页列出当前用户可管理的回收站批次。

    Args:
        user: 当前用户。
        page: 页码。
        page_size: 每页条数。

    Returns:
        tuple[list[dict], int]: 批次列表与总数。
    """
    page = parse_positive_int(page, 'page')
    page_size = parse_positive_int(
        page_size, 'page_size', 20, 100, strict_max=True
    )
    rows = (
        db.session.query(
            Node.delete_batch_id,
            db.func.max(Node.deleted_at),
            db.func.count(Node.id),
        )
        .filter(Node.delete_batch_id.isnot(None))
        .group_by(Node.delete_batch_id)
        .order_by(db.func.max(Node.deleted_at).desc())
        .all()
    )

    visible = []
    for batch_id, deleted_at, node_count in rows:
        nodes = (
            Node.query.filter_by(delete_batch_id=batch_id)
            .order_by(Node.depth.asc(), Node.id.asc())
            .all()
        )
        if not nodes:
            continue
        root = nodes[0]
        if _batch_permission(user, nodes) != 'allowed':
            continue
        visible.append({
            'batch_id': batch_id,
            'root_id': root.id,
            'root_name': root.name,
            'root_type': root.node_type,
            'node_count': node_count,
            'deleted_at': deleted_at.isoformat() if deleted_at else None,
            'can_restore': True,
        })

    total = len(visible)
    start = (page - 1) * page_size
    return visible[start:start + page_size], total


def _check_restore_conflicts(nodes):
    """恢复前校验父节点与同级名称冲突。"""
    roots = _roots(nodes)
    for root in roots:
        if root.parent_id is not None:
            parent = db.session.get(Node, root.parent_id)
            if parent is None or parent.deleted_at is not None:
                raise ApiError('父节点不存在或已删除，无法恢复', 409)
        if root.node_type == 'category':
            conflict = Node.query.filter(
                Node.parent_id == root.parent_id,
                Node.node_type == 'category',
                Node.name == root.name,
                Node.deleted_at.is_(None),
            ).first()
            if conflict:
                raise ApiError(f'同级已存在同名分类：{root.name}', 409)
        elif root.node_type == 'table':
            conflict = Node.query.filter(
                Node.node_type == 'table',
                Node.name == root.name,
                Node.deleted_at.is_(None),
            ).first()
            if conflict:
                raise ApiError(f'资料表显示名已存在：{root.name}', 409)


def restore_batch(user, batch_id):
    """
    按批次整棵恢复节点。

    Args:
        user: 操作人。
        batch_id: 删除批次号。

    Returns:
        int: 恢复的节点数。
    """
    nodes = _batch_nodes(batch_id)
    _require_batch_manage(user, nodes)
    _check_restore_conflicts(nodes)
    for node in nodes:
        node.deleted_at = None
        node.delete_batch_id = None
        node.updated_by = user.id
    db.session.flush()
    return len(nodes)


def _purge_batch_unchecked(batch_id):
    """不校验权限地物理删除一个批次，供定时清理复用。"""
    nodes = _batch_nodes(batch_id)
    handlers = {}
    for node in nodes:
        handlers.setdefault(node.node_type, []).append(node)
    for node_type, items in handlers.items():
        handler = PURGE_HANDLERS.get(node_type)
        if handler is None:
            raise ApiError(
                f'{node_type} 类型的物理清理尚未启用，请先完成对应模块',
                409,
            )
        handler(items)

    ids = [node.id for node in nodes]
    NodeAcl.query.filter(NodeAcl.node_id.in_(ids)).delete(synchronize_session=False)
    Node.query.filter(Node.id.in_(ids)).delete(synchronize_session=False)
    for node in nodes:
        db.session.expunge(node)
    db.session.flush()
    return len(nodes)


def purge_batch(user, batch_id, confirm_name):
    """
    彻底删除一个回收站批次。

    Args:
        user: 操作人。
        batch_id: 删除批次号。
        confirm_name: 用户输入的根节点名称。

    Returns:
        int: 物理删除的节点数。
    """
    nodes = _batch_nodes(batch_id)
    _require_batch_manage(user, nodes)
    root = nodes[0]
    if (confirm_name or '').strip() != root.name:
        raise ApiError('输入的条目名称不匹配，无法彻底删除')
    return _purge_batch_unchecked(batch_id)


def purge_expired(days=30):
    """
    清理超过保留期的回收站批次。

    Args:
        days: 保留天数。

    Returns:
        int: 物理删除的节点总数。
    """
    cutoff = datetime.now() - timedelta(days=days)
    batch_ids = [
        row[0]
        for row in db.session.query(Node.delete_batch_id)
        .filter(Node.deleted_at < cutoff, Node.delete_batch_id.isnot(None))
        .distinct()
        .all()
    ]
    removed = 0
    for batch_id in batch_ids:
        removed += _purge_batch_unchecked(batch_id)
    return removed


def purge_document_nodes(nodes):
    """
    彻底删除文档：先删版本文件与插图目录，再删文档与版本记录。

    Args:
        nodes: 属于 document 类型的节点列表。
    """
    import os
    import shutil

    from ..models.document import Document, DocumentVersion
    from ..utils.paths import get_upload_folder
    from .document_files import remove_version_file

    documents = Document.query.filter(
        Document.node_id.in_([node.id for node in nodes])
    ).all()
    for document in documents:
        versions = DocumentVersion.query.filter_by(document_id=document.id).all()
        for version in versions:
            remove_version_file(version)
            db.session.delete(version)
        shutil.rmtree(
            os.path.join(
                get_upload_folder(), 'documents', str(document.id), 'images',
            ),
            ignore_errors=True,
        )
        db.session.delete(document)
    db.session.flush()


register_purge_handler('document', purge_document_nodes)


def purge_table_nodes(nodes):
    """
    彻底删除资料表：先删附件与物理表，再删元数据。

    Args:
        nodes: 属于 table 类型的节点列表。
    """
    from ..models.table_meta import TableMeta
    from .attachments import purge_attachments_for_table
    from .table_schema import drop_physical_table

    meta_rows = TableMeta.query.filter(
        TableMeta.node_id.in_([node.id for node in nodes])
    ).all()
    for meta in meta_rows:
        purge_attachments_for_table(meta)
        drop_physical_table(db.engines['data'], meta.physical_name)
        db.session.delete(meta)
    db.session.flush()


register_purge_handler('table', purge_table_nodes)
