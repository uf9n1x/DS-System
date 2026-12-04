"""Excel/CSV 导入、类型推断与错误报告测试。"""

from io import BytesIO

import pytest
from openpyxl import Workbook, load_workbook

from backend.errors import ApiError
from backend.services.table_import import (
    build_error_report,
    import_into_new_table,
    import_rows,
    infer_columns,
)
from backend.services.table_rows import list_rows
from backend.services.tables import create_table
from tests.helpers import create_node


def _xlsx(rows):
    """把二维列表写成 xlsx 字节。"""
    workbook = Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


@pytest.fixture()
def table(app, db_session, make_user):
    """构造导入目标表。"""
    admin = make_user('fixture_admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', [
        {'display_name': '姓名', 'field_type': 'text', 'is_required': True},
        {'display_name': '年龄', 'field_type': 'int'},
        {'display_name': '生日', 'field_type': 'date'},
    ])
    db_session.commit()
    return meta


def test_infer_columns_detects_types():
    """类型推断识别文本、整数、小数、日期、布尔。"""
    data = _xlsx([
        ['姓名', '年龄', '分数', '生日', '在职'],
        ['张三', 30, 95.5, '2020-01-02', '是'],
        ['李四', 28, 88.0, '2021-02-03', '否'],
    ])

    columns = infer_columns(data, 'demo.xlsx')

    assert [item['display_name'] for item in columns] == [
        '姓名', '年龄', '分数', '生日', '在职',
    ]
    assert [item['field_type'] for item in columns] == [
        'text', 'int', 'decimal', 'date', 'bool',
    ]


def test_infer_columns_falls_back_to_text():
    """混合列退化为单行文本。"""
    columns = infer_columns(_xlsx([['备注'], ['abc'], [123]]), 'demo.xlsx')
    assert columns[0]['field_type'] == 'text'


def test_infer_columns_rejects_empty_and_duplicate_headers():
    """空表头与重复表头必须拒绝。"""
    with pytest.raises(ApiError):
        infer_columns(_xlsx([['姓名', ''], ['a', 'b']]), 'demo.xlsx')
    with pytest.raises(ApiError) as exc:
        infer_columns(_xlsx([['姓名', '姓名'], ['a', 'b']]), 'demo.xlsx')
    assert '重复' in exc.value.message


def test_import_into_new_table_creates_table_and_rows(
    app, db_session, make_user
):
    """导入建表同时写入数据。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    data = _xlsx([['姓名', '年龄'], ['张三', 30], ['李四', 28]])

    meta, count = import_into_new_table(
        admin, parent.id, '导入表', data, 'demo.xlsx'
    )
    db_session.commit()

    assert count == 2
    items, total = list_rows(meta)
    assert total == 2
    assert items[0]['f_1'] == '张三'


def test_import_into_new_table_applies_overrides(app, db_session, make_user):
    """导入建表支持覆盖推断出的字段类型。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    data = _xlsx([['编号', '姓名'], ['001', '张三']])

    meta, _ = import_into_new_table(
        admin, parent.id, '覆盖表', data, 'demo.xlsx',
        field_overrides=[{'field_type': 'text'}, {'field_type': 'text'}],
    )
    db_session.commit()

    assert [field.field_type for field in meta.fields] == ['text', 'text']


def test_import_rows_is_all_or_nothing(app, db_session, make_user, table):
    """任意一行失败则整批回滚。"""
    admin = make_user('admin', role='admin')
    data = _xlsx([
        ['姓名', '年龄', '生日'],
        ['张三', 30, '2020-01-02'],
        ['李四', 28, '2020-13-01'],
    ])

    with pytest.raises(ApiError) as exc:
        import_rows(table, admin, data, 'demo.xlsx')

    assert exc.value.status_code == 400
    assert exc.value.detail['errors'][0]['row'] == 3
    items, total = list_rows(table)
    assert total == 0


def test_import_rows_reports_row_column_reason(app, db_session, make_user, table):
    """错误报告包含行号、列名与原因。"""
    admin = make_user('admin', role='admin')
    data = _xlsx([
        ['姓名', '年龄', '生日'],
        ['张三', 'abc', '2020-01-02'],
    ])

    with pytest.raises(ApiError) as exc:
        import_rows(table, admin, data, 'demo.xlsx')

    error = exc.value.detail['errors'][0]
    assert error['column'] == '年龄'
    assert '整数' in error['reason']


def test_import_rows_rejects_over_row_limit(app, db_session, make_user, table):
    """超过 5000 行直接拒绝。"""
    admin = make_user('admin', role='admin')
    rows = [['姓名', '年龄', '生日']]
    rows.extend([['张三', 30, '2020-01-02']] * 5001)

    with pytest.raises(ApiError) as exc:
        import_rows(table, admin, _xlsx(rows), 'demo.xlsx')

    assert exc.value.status_code == 400
    assert '5000' in exc.value.message


def test_import_rows_detects_duplicates_against_existing_rows(
    app, db_session, make_user, table
):
    """与表内已有行完全相同的记录会被统计。"""
    admin = make_user('admin', role='admin')
    data = _xlsx([
        ['姓名', '年龄', '生日'],
        ['张三', 30, '2020-01-02'],
    ])
    import_rows(table, admin, data, 'demo.xlsx')
    db_session.commit()

    result = import_rows(table, admin, data, 'demo.xlsx', allow_duplicates=True)
    db_session.commit()

    assert result['duplicate_rows'] == 1
    assert result['imported'] == 1


def test_import_rows_can_abort_on_duplicates(app, db_session, make_user, table):
    """未确认重复时返回 409，不写入。"""
    admin = make_user('admin', role='admin')
    data = _xlsx([
        ['姓名', '年龄', '生日'],
        ['张三', 30, '2020-01-02'],
    ])
    import_rows(table, admin, data, 'demo.xlsx')
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        import_rows(table, admin, data, 'demo.xlsx')

    assert exc.value.status_code == 409
    assert exc.value.detail['duplicate_rows'] == 1
    _, total = list_rows(table)
    assert total == 1


def test_build_error_report_marks_cells_red():
    """错误报告是可下载的 xlsx，错误单元格填充红色。"""
    errors = [{
        'row': 3,
        'column': '年龄',
        'reason': '必须是整数',
        'headers': ['姓名', '年龄'],
        'values': ['张三', 'abc'],
    }]

    workbook = load_workbook(BytesIO(build_error_report(errors)))
    sheet = workbook['导入数据']

    assert sheet.cell(row=1, column=1).value == '姓名'
    assert sheet.cell(row=3, column=2).value == 'abc'
    assert sheet.cell(row=3, column=2).fill.fgColor.rgb.endswith('FFC7CE')
    detail = workbook['错误明细']
    assert detail.cell(row=2, column=1).value == 3
    assert detail.cell(row=2, column=2).value == '年龄'


def _attachment_table(db_session, admin):
    """构造“姓名 + 附件”的表，供导入测试使用。"""
    from backend.services.tables import update_table_structure

    parent = create_node(db_session, '附件项目')
    meta = create_table(admin, parent.id, '附件材料表', '', [
        {'display_name': '姓名', 'field_type': 'text'},
    ])
    update_table_structure(admin, meta.id, {
        'version': meta.version,
        'add_fields': [{'display_name': '附件', 'field_type': 'attachment'}],
    })
    db_session.commit()
    db_session.expire_all()
    return db_session.get(type(meta), meta.id)


def test_import_table_with_attachment_field_ignores_attachment_column(
    app, db_session, make_user
):
    """含附件字段的表导入只含文本列时必须成功。"""
    admin = make_user('admin', role='admin')
    meta = _attachment_table(db_session, admin)

    result = import_rows(
        meta, admin, _xlsx([['姓名'], ['张三']]), 'demo.xlsx'
    )
    db_session.commit()
    rows, _ = list_rows(meta, page_size=10)

    assert result['imported'] == 1
    assert rows[0]['f_1'] == '张三'


def test_import_table_missing_text_column_still_fails(
    app, db_session, make_user
):
    """缺少文本列仍然返回 400，且错误只提文本列。"""
    admin = make_user('admin', role='admin')
    meta = _attachment_table(db_session, admin)

    with pytest.raises(ApiError) as exc:
        import_rows(meta, admin, _xlsx([['备注'], ['x']]), 'demo.xlsx')

    assert exc.value.status_code == 400
    assert '缺少列' in exc.value.message
    assert '附件' not in exc.value.message
