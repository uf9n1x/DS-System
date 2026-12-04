"""导出 xlsx、csv 与含附件 zip 测试。"""

from io import BytesIO
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook

from backend.errors import ApiError
from backend.extensions import db
from backend.services.table_export import export_table
from backend.services.table_rows import create_row
from backend.services.tables import create_table
from tests.helpers import create_node


@pytest.fixture()
def table(app, db_session, make_user):
    """构造带数据的导出表。"""
    admin = make_user('fixture_admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', [
        {'display_name': '姓名', 'field_type': 'text'},
        {'display_name': '年龄', 'field_type': 'int'},
        {'display_name': '生日', 'field_type': 'date'},
    ])
    create_row(meta, admin, {'f_1': '张三', 'f_2': 30, 'f_3': '2020-01-02'})
    create_row(meta, admin, {'f_1': '李四', 'f_2': 28, 'f_3': '2021-02-03'})
    db_session.commit()
    return meta


def test_export_xlsx_has_header_and_rows(app, db_session, make_user, table):
    """xlsx 导出包含显示名表头与全部数据。"""
    admin = make_user('admin', role='admin')

    content, filename, mime = export_table(table, admin, 'xlsx')

    assert filename.endswith('.xlsx')
    assert 'spreadsheetml' in mime
    sheet = load_workbook(BytesIO(content)).active
    assert [cell.value for cell in sheet[1]][:3] == ['姓名', '年龄', '生日']
    assert sheet.max_row == 3
    assert sheet.cell(row=2, column=2).value == 30


def test_export_csv_is_utf8_with_bom(app, db_session, make_user, table):
    """csv 使用 UTF-8 BOM，Excel 打开不乱码。"""
    admin = make_user('admin', role='admin')

    content, filename, mime = export_table(table, admin, 'csv')

    assert filename.endswith('.csv')
    assert content.startswith(b'\xef\xbb\xbf')
    assert '张三'.encode('utf-8') in content


def test_export_respects_filters(app, db_session, make_user, table):
    """按筛选条件导出时只包含命中行。"""
    admin = make_user('admin', role='admin')

    content, _, _ = export_table(table, admin, 'xlsx', filters={'f_1': '张'})
    sheet = load_workbook(BytesIO(content)).active

    assert sheet.max_row == 2
    assert sheet.cell(row=2, column=1).value == '张三'


def test_export_attachment_column_lists_filenames(
    app, db_session, make_user, table
):
    """附件列导出文件名，多值换行分隔。"""
    from backend.models.table_meta import TableField
    from backend.services.attachments import save_attachment
    from backend.services.tables import update_table_structure

    admin = make_user('admin', role='admin')
    update_table_structure(admin, table.id, {
        'version': table.version,
        'add_fields': [{'display_name': '材料', 'field_type': 'attachment'}],
    })
    db_session.expire_all()
    field = TableField.query.filter_by(
        table_meta_id=table.id, field_type='attachment'
    ).one()
    row = create_row(table, admin, {'f_1': '张三'})
    db_session.commit()
    save_attachment(table, field, row['id'], admin, b'hello', 'a.txt')
    save_attachment(table, field, row['id'], admin, b'world', 'b.txt')
    db_session.commit()

    content, _, _ = export_table(table, admin, 'xlsx')
    sheet = load_workbook(BytesIO(content)).active
    headers = [cell.value for cell in sheet[1]]
    column = headers.index('材料') + 1
    target_row = [
        row[0].row for row in sheet.iter_rows(min_row=2)
        if row[0].value == '张三'
    ][-1]

    assert sheet.cell(row=target_row, column=column).value == 'a.txt\nb.txt'


def test_export_with_attachments_returns_zip(app, db_session, make_user, table):
    """导出含附件时返回 zip，内含 Excel 与按行分目录的附件。"""
    from backend.models.table_meta import TableField
    from backend.services.attachments import save_attachment
    from backend.services.tables import update_table_structure

    admin = make_user('admin', role='admin')
    update_table_structure(admin, table.id, {
        'version': table.version,
        'add_fields': [{'display_name': '材料', 'field_type': 'attachment'}],
    })
    db_session.expire_all()
    field = TableField.query.filter_by(
        table_meta_id=table.id, field_type='attachment'
    ).one()
    row = create_row(table, admin, {'f_1': '张三'})
    db_session.commit()
    save_attachment(table, field, row['id'], admin, b'hello', 'a.txt')
    db_session.commit()

    content, filename, mime = export_table(
        table, admin, 'xlsx', include_attachments=True
    )

    assert filename.endswith('.zip')
    assert mime == 'application/zip'
    with ZipFile(BytesIO(content)) as archive:
        names = archive.namelist()
        assert any(name.endswith('.xlsx') for name in names)
        assert f'row_{row["id"]}/a.txt' in names


def test_export_rejects_unknown_format(app, db_session, make_user, table):
    """不支持的导出格式直接拒绝。"""
    admin = make_user('admin', role='admin')
    with pytest.raises(ApiError) as exc:
        export_table(table, admin, 'pdf')
    assert 'xlsx' in exc.value.message


def test_export_requires_view_permission(app, db_session, make_user, table):
    """无 view 权限不能导出。"""
    from backend.services.tables import get_table_meta

    stranger = make_user('stranger')
    with pytest.raises(ApiError) as exc:
        get_table_meta(table.id, stranger, 'view')
    assert exc.value.status_code == 403
    assert '权限' in exc.value.message


def test_int_zero_and_one_export_as_numeric_cells(
    app, db_session, make_user, table
):
    """xlsx 导出中整数 0/1 必须是数值单元格，不能是布尔。"""
    from io import BytesIO

    from openpyxl import load_workbook

    from backend.services.table_rows import create_row

    admin = make_user('admin', role='admin')
    for value in (0, 1, 2):
        create_row(table, admin, {'f_1': '人员', 'f_2': value})
    db_session.commit()

    content, _, _ = export_table(table, admin, 'xlsx')
    sheet = load_workbook(BytesIO(content)).active
    column = [
        sheet.cell(row=index, column=2).value
        for index in range(2, sheet.max_row + 1)
    ]
    types = [
        sheet.cell(row=index, column=2).data_type
        for index in range(2, sheet.max_row + 1)
    ]

    assert column[-3:] == [0, 1, 2]
    assert types[-3:] == ['n', 'n', 'n']


def test_csv_export_content_type_single_charset(
    client, login, make_user, table
):
    """CSV 导出的 Content-Type 只允许一个 charset。"""
    admin = make_user('admin', role='admin')
    response = client.get(
        f'/api/tables/{table.id}/export?format=csv',
        headers=login(admin),
    )

    assert response.status_code == 200
    assert response.headers['Content-Type'].count('charset=') == 1
