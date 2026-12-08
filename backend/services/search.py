"""全局搜索：分类、表显示名、表数据、文档标题与正文。"""

import os
import time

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

# 搜索质量指标（二期 B1）：单次全局搜索的耗时预算与参与行扫描的表数上限
DEFAULT_BUDGET_MS = 1500
DEFAULT_MAX_TABLES_SCANNED = 200

# 排序权重：数值越小越靠前（规格 3.2）
MATCH_ORDER = {
    'name_exact': 0,
    'name_prefix': 1,
    'name_partial': 2,
    'row': 3,
    'content': 4,
}


def _env_int(name, default):
    """
    读取整型环境变量，非法值回落默认。

    Args:
        name: 环境变量名。
        default: 默认值。

    Returns:
        int: 生效值（负数按 0 处理）。
    """
    raw = os.getenv(name)
    if raw is None or str(raw).strip() == '':
        return default
    try:
        return max(int(str(raw).strip()), 0)
    except (TypeError, ValueError):
        return default


def budget_ms():
    """
    返回单次搜索的耗时预算。

    Returns:
        int: 毫秒；0 表示不限制。
    """
    return _env_int('SEARCH_BUDGET_MS', DEFAULT_BUDGET_MS)


def max_tables_scanned():
    """
    返回参与行扫描的表数上限。

    Returns:
        int: 表数；0 表示不限制。
    """
    return _env_int('SEARCH_MAX_TABLES_SCANNED', DEFAULT_MAX_TABLES_SCANNED)


def match_kind(title, keyword):
    """
    判定标题命中类型。

    Args:
        title: 节点名。
        keyword: 关键词。

    Returns:
        str: name_exact / name_prefix / name_partial / 空串（未命中）。
    """
    if not title or not keyword:
        return ''
    if title == keyword:
        return 'name_exact'
    position = title.find(keyword)
    if position == 0:
        return 'name_prefix'
    if position > 0:
        return 'name_partial'
    return ''


def _sort_results(results):
    """
    按权重排序：命中类型 → 标题长度（短的更精确）→ id。

    Args:
        results: 结果列表（每项含 match 与 title）。

    Returns:
        list[dict]: 排序后的列表。
    """
    return sorted(
        results,
        key=lambda item: (
            MATCH_ORDER.get(item.get('match'), 9),
            len(item.get('title') or ''),
            item.get('id') or 0,
        ),
    )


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
    matched = [
        node for node in nodes if keyword in node.name
    ]
    results = [{
        'id': node.id,
        'title': node.name,
        'node_type': node.node_type,
        'snippet': build_snippet(node.name, keyword),
        'permission': permissions.get(node.id),
        'match': match_kind(node.name, keyword),
    } for node in matched]
    return _sort_results(results)[:limit]


def search_tables(user, keyword, limit=20, scanned_state=None):
    """
    搜索表显示名与文本字段内容。

    性能约定（二期 B1）：
    - TableMeta 用一次 `node_id IN (...)` 批量取，不再逐节点查；
    - 物理表仍需逐表扫描（列不同，无法安全 UNION），但受
      `SEARCH_MAX_TABLES_SCANNED` 限制，超出即停止并置 `truncated`。

    Args:
        user: 当前用户。
        keyword: 关键词。
        limit: 最大条数。
        scanned_state: 可选的可变字典，用于回传 truncated/tables_scanned。

    Returns:
        list[dict]: 命中的表或行，已按权重排序。
    """
    state = scanned_state if scanned_state is not None else {}
    nodes, permissions = _visible_nodes(user, [NODE_TABLE])
    if not nodes:
        return []

    # 一次批量读取全部表元数据，消除"每节点两次 TableMeta 查询"
    metas = {
        meta.node_id: meta
        for meta in TableMeta.query.filter(
            TableMeta.node_id.in_([node.id for node in nodes])
        ).all()
    }

    results = []
    scanned = 0
    budget = max_tables_scanned()
    for node in nodes:
        meta = metas.get(node.id)
        kind = match_kind(node.name, keyword)
        name_result = None
        if kind:
            name_result = {
                'id': node.id,
                'title': node.name,
                'node_type': node.node_type,
                'snippet': build_snippet(node.name, keyword),
                'permission': permissions.get(node.id),
                'match': kind,
                'table_id': meta.id if meta else None,
                'row_match_count': 0,
                'row_limit': TABLE_ROW_LIMIT,
                'row_truncated': False,
            }
        if meta is None:
            if name_result:
                results.append(name_result)
            continue
        fields = [
            field for field in active_fields(meta)
            if field['field_type'] in SEARCHABLE_FIELD_TYPES
        ]
        if not fields:
            if name_result:
                results.append(name_result)
            continue
        if budget and scanned >= budget:
            state['truncated'] = True
            if name_result:
                results.append(name_result)
            continue
        scanned += 1
        clauses = ' OR '.join(
            f'`{field["name"]}` LIKE :kw' for field in fields
        )
        with db.engines['data'].connect() as connection:
            match_total = int(connection.execute(
                text(
                    f'SELECT COUNT(*) FROM `{meta.physical_name}` '
                    f'WHERE {clauses}'
                ),
                {'kw': f'%{keyword}%'},
            ).scalar_one())
            if match_total == 0:
                if name_result:
                    results.append(name_result)
                continue
            rows = connection.execute(
                text(
                    'SELECT id, '
                    + ', '.join(f'`{field["name"]}`' for field in fields)
                    + f' FROM `{meta.physical_name}` WHERE {clauses} LIMIT :limit'
                ),
                {'kw': f'%{keyword}%', 'limit': TABLE_ROW_LIMIT},
            ).mappings().all()
        row_results = []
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
            row_results.append({
                'id': node.id,
                'title': node.name,
                'node_type': node.node_type,
                'snippet': build_snippet(str(row[hit['name']]), keyword),
                'permission': permissions.get(node.id),
                'match': 'row',
                'row_id': row['id'],
                'field': hit['display_name'],
                'table_id': meta.id,
                'row_match_count': match_total,
                'row_limit': TABLE_ROW_LIMIT,
            })
        truncated_rows = match_total > len(row_results)
        for row_result in row_results:
            row_result['row_truncated'] = truncated_rows
        if name_result:
            name_result['row_match_count'] = match_total
            name_result['row_truncated'] = truncated_rows
            results.append(name_result)
        results.extend(row_results)
    state['tables_scanned'] = scanned
    return _sort_results(results)[:limit]


def search_documents(user, keyword, limit=20):
    """
    搜索文档标题、说明与正文。

    性能约定（二期 B1）：Document 与 DocumentVersion 各用一次 `IN` 批量查询，
    不再"每文档节点两次查询"。

    Args:
        user: 当前用户。
        keyword: 关键词。
        limit: 最大条数。

    Returns:
        list[dict]: 命中的文档，已按权重排序。
    """
    nodes, permissions = _visible_nodes(user, [NODE_DOCUMENT])
    if not nodes:
        return []
    node_ids = [node.id for node in nodes]

    documents = {
        document.node_id: document
        for document in Document.query.filter(
            Document.node_id.in_(node_ids)
        ).all()
    }
    if not documents:
        return []

    # 正文命中：每个文档只取最新版本，用窗口外的做法是"取版本号最大的那条"
    content_hits = {}
    rows = (
        db.session.query(
            DocumentVersion.document_id,
            DocumentVersion.content_text,
            DocumentVersion.version_no,
        )
        .filter(
            DocumentVersion.document_id.in_(
                [document.id for document in documents.values()]
            ),
            DocumentVersion.content_text.like(f'%{keyword}%'),
        )
        .order_by(DocumentVersion.version_no.desc())
        .all()
    )
    for document_id, content_text, _version_no in rows:
        content_hits.setdefault(document_id, content_text)

    results = []
    for node in nodes:
        document = documents.get(node.id)
        if document is None:
            continue
        kind = match_kind(node.name, keyword)
        if kind:
            snippet = build_snippet(node.name, keyword)
            match = kind
        elif document.description and keyword in document.description:
            snippet = build_snippet(document.description, keyword)
            match = 'content'
        elif document.id in content_hits:
            snippet = build_snippet(content_hits[document.id], keyword)
            match = 'content'
        else:
            continue
        results.append({
            'id': document.id,
            'document_id': document.id,
            'node_id': node.id,
            'title': node.name,
            'node_type': node.node_type,
            'snippet': snippet,
            'permission': permissions.get(node.id),
            'match': match,
        })
    return _sort_results(results)[:limit]


def global_search(user, keyword, limit=20):
    """
    执行全局搜索并按类型分组。

    Args:
        user: 当前用户。
        keyword: 关键词。
        limit: 每组最大条数。

    Returns:
        dict: keyword / categories / tables / documents / total /
            truncated（表数被截断）/ degraded（超时跳过后续类别）/
            elapsed_ms（实际耗时）。
    """
    started = time.perf_counter()
    budget = budget_ms()
    state = {'truncated': False}
    degraded = False

    def _over_budget():
        """是否已超出耗时预算（0 表示不限）。"""
        if budget == 0:
            return False
        return (time.perf_counter() - started) * 1000 > budget

    categories = search_categories(user, keyword, limit)
    if _over_budget():
        degraded = True
        tables, documents = [], []
    else:
        tables = search_tables(user, keyword, limit, scanned_state=state)
        if _over_budget():
            degraded = True
            documents = []
        else:
            documents = search_documents(user, keyword, limit)

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    return {
        'keyword': keyword,
        'categories': categories,
        'tables': tables,
        'documents': documents,
        'total': len(categories) + len(tables) + len(documents),
        'table_row_limit': TABLE_ROW_LIMIT,
        'truncated': bool(state.get('truncated')),
        'tables_scanned': state.get('tables_scanned', 0),
        'degraded': degraded,
        'elapsed_ms': elapsed_ms,
    }
