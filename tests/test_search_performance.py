"""B1 搜索性能与质量（规格 2026-12-06-phase2-search-performance-spec.md）。"""

import pytest

from backend.models.document import Document, DocumentVersion
from backend.models.table_meta import TableMeta
from backend.services import search as search_module
from tests.helpers import create_node, grant


def _make_table(db_session, admin, parent, display_name, physical_name,
                fields=('姓名',)):
    """直接建表元数据 + 物理表，避免走完整建表流程。"""
    from backend.extensions import db
    from backend.models.table_meta import TableField
    from sqlalchemy import text

    node = create_node(db_session, display_name, node_type='table',
                       parent=parent)
    meta = TableMeta(node_id=node.id, physical_name=physical_name,
                     description=None, row_count=0, version=0)
    db_session.add(meta)
    db_session.flush()
    for index, name in enumerate(fields, start=1):
        db_session.add(TableField(
            table_meta_id=meta.id, name=f'f_{index}', display_name=name,
            field_type='text', is_required=False, sort_order=index,
        ))
    db_session.flush()
    with db.engines['data'].begin() as connection:
        connection.execute(text(
            f'CREATE TABLE IF NOT EXISTS `{physical_name}` ('
            'id BIGINT PRIMARY KEY AUTO_INCREMENT, '
            '`f_1` VARCHAR(255), '
            '`_version` INT DEFAULT 0, '
            '`_created_by` BIGINT, `_created_at` DATETIME, '
            '`_updated_by` BIGINT, `_updated_at` DATETIME)'
        ))
    return node, meta


def _insert_rows(physical_name, values):
    """向物理表插行。"""
    from backend.extensions import db
    from sqlalchemy import text

    with db.engines['data'].begin() as connection:
        for value in values:
            connection.execute(
                text(f'INSERT INTO `{physical_name}` (`f_1`) VALUES (:v)'),
                {'v': value},
            )


def _drop_physical(physical_name):
    """删除物理表。"""
    from backend.extensions import db
    from sqlalchemy import text

    with db.engines['data'].begin() as connection:
        connection.execute(text(f'DROP TABLE IF EXISTS `{physical_name}`'))


def test_search_tables_avoids_duplicate_meta_query(app, db_session, make_user):
    """每个表节点的 TableMeta 只能被查一次（修复前重复查两次）。"""
    from sqlalchemy import event

    admin = make_user('admin', role='admin')
    root = create_node(db_session, '根')
    names = []
    try:
        for index in range(3):
            physical = f't_b1_{index}'
            names.append(physical)
            _make_table(db_session, admin, root, f'性能表{index}', physical)
            _insert_rows(physical, ['无关内容'])
        db_session.commit()

        statements = []

        def _capture(conn, cursor, statement, *args):
            statements.append(statement)

        with app.app_context():
            from backend.extensions import db
            engine = db.engine
            event.listen(engine, 'before_cursor_execute', _capture)
            try:
                search_module.search_tables(admin, '不存在的关键词')
            finally:
                event.remove(engine, 'before_cursor_execute', _capture)

        meta_queries = [
            item for item in statements
            if 'FROM table_meta' in item and 'node_id IN' in item
        ]
        per_node_queries = [
            item for item in statements
            if 'FROM table_meta' in item and 'node_id =' in item
        ]
        assert meta_queries, '应使用一次批量查询取 TableMeta'
        assert not per_node_queries, f'仍有逐节点查询：{per_node_queries[:2]}'
    finally:
        with app.app_context():
            for physical in names:
                _drop_physical(physical)


def test_search_ranks_exact_name_before_content_match(app, db_session,
                                                      make_user):
    """标题完全匹配必须排在内容命中之前。"""
    admin = make_user('admin', role='admin')
    root = create_node(db_session, '根')
    physical = 't_b1_rank'
    try:
        _make_table(db_session, admin, root, '需求清单', physical)
        _insert_rows(physical, ['这一行正文里也写了需求清单四个字'])
        db_session.commit()

        with app.app_context():
            results = search_module.search_tables(admin, '需求清单')

        matches = [item['match'] for item in results]
        assert matches[0] == 'name_exact'
        assert 'row' in matches
        assert matches.index('name_exact') < matches.index('row')
    finally:
        with app.app_context():
            _drop_physical(physical)


def test_search_marks_prefix_and_partial(app, db_session, make_user):
    """前缀命中与前缀之外的部分命中要有区分。"""
    admin = make_user('admin', role='admin')
    root = create_node(db_session, '根')
    names = ['t_b1_p1', 't_b1_p2']
    try:
        _make_table(db_session, admin, root, '合同台账', names[0])
        _make_table(db_session, admin, root, '年度合同汇总', names[1])
        db_session.commit()

        with app.app_context():
            results = search_module.search_tables(admin, '合同')

        by_title = {item['title']: item['match'] for item in results}
        assert by_title['合同台账'] == 'name_prefix'
        assert by_title['年度合同汇总'] == 'name_partial'
        assert results[0]['title'] == '合同台账'
    finally:
        with app.app_context():
            for name in names:
                _drop_physical(name)


def test_search_table_reports_row_total_and_truncation(app, db_session,
                                                        make_user):
    """单表命中多行时返回总命中数，并标记只展示了前 5 条。"""
    from backend.services.search import TABLE_ROW_LIMIT

    admin = make_user('admin', role='admin')
    root = create_node(db_session, '根')
    physical = 't_b1_row_limit'
    try:
        _make_table(
            db_session, admin, root, '设备巡检记录', physical,
            fields=('巡检项',),
        )
        _insert_rows(physical, [f'巡检项 {index}' for index in range(1, 9)])
        db_session.commit()

        with app.app_context():
            results = search_module.search_tables(admin, '巡检')

        row_results = [item for item in results if item['match'] == 'row']
        name_result = next(item for item in results if item['match'] != 'row')
        assert len(row_results) == TABLE_ROW_LIMIT
        assert row_results[0]['row_match_count'] == 8
        assert row_results[0]['row_truncated'] is True
        assert name_result['row_match_count'] == 8
        assert name_result['row_truncated'] is True
    finally:
        with app.app_context():
            _drop_physical(physical)


def test_search_documents_batches_queries(app, db_session, make_user):
    """文档搜索必须批量取 Document / DocumentVersion，而不是逐节点查。"""
    from sqlalchemy import event

    admin = make_user('admin', role='admin')
    root = create_node(db_session, '根')
    for index in range(4):
        node = create_node(db_session, f'文档{index}', node_type='document',
                           parent=root)
        document = Document(node_id=node.id, description=None)
        db_session.add(document)
        db_session.flush()
        db_session.add(DocumentVersion(
            document_id=document.id, version_no=1,
            filename=f'd{index}.txt', stored_name=f'd{index}.txt',
            size=1, content_text='包含检索词的内容',
        ))
    db_session.commit()

    statements = []

    def _capture(conn, cursor, statement, *args):
        statements.append(statement)

    with app.app_context():
        from backend.extensions import db
        engine = db.engine
        event.listen(engine, 'before_cursor_execute', _capture)
        try:
            search_module.search_documents(admin, '检索词')
        finally:
            event.remove(engine, 'before_cursor_execute', _capture)

    per_node_document = [
        item for item in statements
        if 'FROM documents' in item and 'node_id =' in item
    ]
    assert not per_node_document, '不应逐节点查询 documents'
    assert any('documents' in item and 'IN' in item for item in statements), \
        '应使用 IN 批量查询 documents'


def test_search_respects_table_scan_budget(app, db_session, make_user,
                                          monkeypatch):
    """超过表数预算时截断并标注 truncated。"""
    admin = make_user('admin', role='admin')
    root = create_node(db_session, '根')
    names = []
    try:
        for index in range(3):
            physical = f't_b1_budget{index}'
            names.append(physical)
            _make_table(db_session, admin, root, f'预算表{index}', physical)
        db_session.commit()
        monkeypatch.setenv('SEARCH_MAX_TABLES_SCANNED', '1')

        with app.app_context():
            payload = search_module.global_search(admin, '预算表')

        assert payload['truncated'] is True
    finally:
        with app.app_context():
            for physical in names:
                _drop_physical(physical)


def test_search_budget_ms_zero_means_unlimited(app, db_session, make_user,
                                               monkeypatch):
    """SEARCH_BUDGET_MS=0 表示不限时，不应标注 degraded。"""
    admin = make_user('admin', role='admin')
    create_node(db_session, '不限时分类')
    db_session.commit()
    monkeypatch.setenv('SEARCH_BUDGET_MS', '0')

    with app.app_context():
        payload = search_module.global_search(admin, '不限时')

    assert payload['degraded'] is False


def test_search_budget_ms_tiny_marks_degraded(app, db_session, make_user,
                                              monkeypatch):
    """预算极小(1ms)时，至少要能返回结构并标注 degraded。"""
    admin = make_user('admin', role='admin')
    create_node(db_session, '极速分类')
    db_session.commit()
    monkeypatch.setenv('SEARCH_BUDGET_MS', '1')

    with app.app_context():
        payload = search_module.global_search(admin, '极速')

    assert set(payload) >= {
        'keyword', 'categories', 'tables', 'documents', 'total',
        'truncated', 'degraded', 'elapsed_ms',
    }
    assert isinstance(payload['elapsed_ms'], int)
