"""全局搜索：分类、表显示名、表数据、文档标题与正文。"""

from sqlalchemy import text

from ..extensions import db
from ..models.document import Document, DocumentVersion
from ..models.node import NODE_CATEGORY, NODE_DOCUMENT, NODE_TABLE, Node
from ..models.table_meta import TableMeta
from .acl import effective_permission_map
from .tables import active_fields

SNIPPET_RADIUS = 30
TABLE_ROW_LIMIT = 5
SEARCHABLE_FIELD_TYPES = ('text', 'textarea', 'select')


def build_snippet(content, keyword, radius=SNIPPET_RADIUS):
    """
    截取关键词前后固定长度的摘要。

    Args:
        content: 原文。
        keyword: 关键词。
        radius: 前后保留字数。

    Returns:
        str: 带省略号的摘要。
    """
    if not content or not keyword:
        return ''
    position = content.find(keyword)
    if position < 0:
        return content[:radius * 2] + ('…' if len(content) > radius * 2 else '')
    start = max(position - radius, 0)
    end = min(position + len(keyword) + radius, len(content))
    prefix = '…' if start > 0 else ''
    suffix = '…' if end < len(content) else ''
    return f'{prefix}{content[start:end]}{suffix}'


def _visible_nodes(user, node_types):
    """
    返回指定类型且当前用户有权限、且不因保密被隐藏的节点。

    Args:
        user: 当前用户。
        node_types: 节点类型列表。

    Returns:
        tuple[list[Node], dict[int, str]]: 可见节点与权限映射。
    """
    nodes = Node.query.filter(
        Node.deleted_at.is_(None),
        Node.node_type.in_(node_types),
    ).order_by(Node.depth.asc(), Node.sort_order.asc()).all()
    permissions = effective_permission_map(user, nodes)
    visible = [
        node for node in nodes
        if permissions.get(node.id) is not None
    ]
    if not visible:
        return [], permissions

    from .nodes import confidential_ancestor_ids

    hidden_ids = confidential_ancestor_ids(visible, user)
    return [node for node in visible if node.id not in hidden_ids], permissions


def search_categories(user, keyword, limit=20):
    """
    搜索分类名。

    Args:
        user: 当前用户。
        keyword: 关键词。
        limit: 最大条数。

    Returns:
        list[dict]: 命中的分类。
    """
    nodes, permissions = _visible_nodes(user, [NODE_CATEGORY])
    matched = [node for node in nodes if keyword in node.name]
    return [{
        'id': node.id,
        'title': node.name,
        'node_type': node.node_type,
        'snippet': build_snippet(node.name, keyword),
        'permission': permissions.get(node.id),
    } for node in matched[:limit]]


def search_tables(user, keyword, limit=20):
    """
    搜索表显示名与文本字段内容。

    Args:
        user: 当前用户。
        keyword: 关键词。
        limit: 最大条数。

    Returns:
        list[dict]: 命中的表或行。
    """
    nodes, permissions = _visible_nodes(user, [NODE_TABLE])
    results = []
    for node in nodes:
        if keyword in node.name:
            meta = TableMeta.query.filter_by(node_id=node.id).first()
            results.append({
                'id': node.id,
                'title': node.name,
                'node_type': node.node_type,
                'snippet': build_snippet(node.name, keyword),
                'permission': permissions.get(node.id),
                'match': 'name',
                'table_id': meta.id if meta else None,
            })
        meta = TableMeta.query.filter_by(node_id=node.id).first()
        if meta is None:
            continue
        fields = [
            field for field in active_fields(meta)
            if field['field_type'] in SEARCHABLE_FIELD_TYPES
        ]
        if not fields:
            continue
        clauses = ' OR '.join(
            f'`{field["name"]}` LIKE :kw' for field in fields
        )
        with db.engines['data'].connect() as connection:
            rows = connection.execute(
                text(
                    'SELECT id, '
                    + ', '.join(f'`{field["name"]}`' for field in fields)
                    + f' FROM `{meta.physical_name}` WHERE {clauses} LIMIT :limit'
                ),
                {'kw': f'%{keyword}%', 'limit': TABLE_ROW_LIMIT},
            ).mappings().all()
        for row in rows:
            hit = next(
                (
                    field for field in fields
                    if keyword in str(row[field['name']] or '')
                ),
                None,
            )
            if hit is None:
                continue
            results.append({
                'id': node.id,
                'title': node.name,
                'node_type': node.node_type,
                'snippet': build_snippet(str(row[hit['name']]), keyword),
                'permission': permissions.get(node.id),
                'match': 'row',
                'row_id': row['id'],
                'field': hit['display_name'],
                'table_id': meta.id,
            })
    return results[:limit]


def search_documents(user, keyword, limit=20):
    """
    搜索文档标题、说明与正文。

    Args:
        user: 当前用户。
        keyword: 关键词。
        limit: 最大条数。

    Returns:
        list[dict]: 命中的文档。
    """
    nodes, permissions = _visible_nodes(user, [NODE_DOCUMENT])
    results = []
    for node in nodes:
        document = Document.query.filter_by(node_id=node.id).first()
        if document is None:
            continue
        if keyword in node.name:
            snippet = build_snippet(node.name, keyword)
        elif document.description and keyword in document.description:
            snippet = build_snippet(document.description, keyword)
        else:
            versions = DocumentVersion.query.filter(
                DocumentVersion.document_id == document.id,
                DocumentVersion.content_text.like(f'%{keyword}%'),
            ).order_by(DocumentVersion.version_no.desc()).all()
            if not versions:
                continue
            snippet = build_snippet(versions[0].content_text, keyword)
        results.append({
            'id': document.id,
            'document_id': document.id,
            'node_id': node.id,
            'title': node.name,
            'node_type': node.node_type,
            'snippet': snippet,
            'permission': permissions.get(node.id),
        })
    return results[:limit]


def global_search(user, keyword, limit=20):
    """
    执行全局搜索并按类型分组。

    Args:
        user: 当前用户。
        keyword: 关键词。
        limit: 每组最大条数。

    Returns:
        dict: categories/tables/documents 与总数。
    """
    categories = search_categories(user, keyword, limit)
    tables = search_tables(user, keyword, limit)
    documents = search_documents(user, keyword, limit)
    return {
        'keyword': keyword,
        'categories': categories,
        'tables': tables,
        'documents': documents,
        'total': len(categories) + len(tables) + len(documents),
    }
