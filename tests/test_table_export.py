"""导出 xlsx、csv 与含附件 zip 测试。"""

from io import BytesIO
from urllib.parse import unquote
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook

from backend.errors import ApiError
from backend.extensions import db
from backend.services.table_export import export_table
from backend.services.table_rows import create_row
from backend.services.tables import create_table
from tests.helpers import create_node


def _root_node(client, headers, name='导出根'):
    """建一个根分类并返回其 ID（导出用例需要分类下挂表）。"""
    response = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': name,
    }, headers=headers)
    assert response.status_code == 201, response.get_json()
    return response.get_json()['node']['id']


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


# ── B6：导出防呆上限与行数提示（2026-12-06 拍板：不设用户可见硬拦截）────────────

def test_export_has_no_visible_row_cap(client, login, make_user):
    """
    导出必须包含全部行，不因内部批大小 200 而截断。

    这是 B6 的核心回归：`EXPORT_PAGE_SIZE` 是内部翻页批大小，
    不是用户可见上限。修复前有人误以为导出会被截到 200 行。
    """
    from io import BytesIO as _BytesIO

    from openpyxl import load_workbook

    admin = make_user('admin', role='admin')
    headers = login(admin)
    table = client.post('/api/tables', json={
        'parent_id': _root_node(client, headers),
        'display_name': '导出全量',
        'fields': [{'display_name': '姓名', 'field_type': 'text'}],
    }, headers=headers).get_json()['table']
    for index in range(450):
        client.post(f"/api/tables/{table['id']}/rows",
                    json={'values': {'f_1': f'行{index}'}}, headers=headers)

    response = client.get(f"/api/tables/{table['id']}/export?format=xlsx",
                          headers=headers)

    assert response.status_code == 200
    sheet = load_workbook(_BytesIO(response.data)).worksheets[0]
    assert sheet.max_row == 451, '450 行数据 + 1 行表头，不能被截断'


def test_export_reports_row_count_header(client, login, make_user):
    """导出响应必须带 X-Export-Rows，供前端显示进度/总量。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table = client.post('/api/tables', json={
        'parent_id': _root_node(client, headers),
        'display_name': '导出行数',
        'fields': [{'display_name': '姓名', 'field_type': 'text'}],
    }, headers=headers).get_json()['table']
    for index in range(5):
        client.post(f"/api/tables/{table['id']}/rows",
                    json={'values': {'f_1': f'行{index}'}}, headers=headers)

    response = client.get(f"/api/tables/{table['id']}/export?format=csv",
                          headers=headers)

    assert response.status_code == 200
    assert response.headers.get('X-Export-Rows') == '5'


def test_export_guard_rejects_over_limit(client, login, make_user,
                                         monkeypatch):
    """超过防呆上限时返回 400 并给出可操作提示（默认上限 20 万，测试调小）。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table = client.post('/api/tables', json={
        'parent_id': _root_node(client, headers),
        'display_name': '导出上限',
        'fields': [{'display_name': '姓名', 'field_type': 'text'}],
    }, headers=headers).get_json()['table']
    for index in range(3):
        client.post(f"/api/tables/{table['id']}/rows",
                    json={'values': {'f_1': f'行{index}'}}, headers=headers)
    monkeypatch.setenv('MAX_EXPORT_ROWS', '2')

    response = client.get(f"/api/tables/{table['id']}/export?format=xlsx",
                          headers=headers)

    assert response.status_code == 400
    message = response.get_json()['error']
    assert '200000' not in message
    assert '导出' in message and '上限' in message


def test_export_guard_limit_is_configurable(client, login, make_user,
                                            monkeypatch):
    """上限可通过 MAX_EXPORT_ROWS 调大，调大后不再拦截。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table = client.post('/api/tables', json={
        'parent_id': _root_node(client, headers),
        'display_name': '导出上限可调',
        'fields': [{'display_name': '姓名', 'field_type': 'text'}],
    }, headers=headers).get_json()['table']
    for index in range(3):
        client.post(f"/api/tables/{table['id']}/rows",
                    json={'values': {'f_1': f'行{index}'}}, headers=headers)
    monkeypatch.setenv('MAX_EXPORT_ROWS', '100')

    response = client.get(f"/api/tables/{table['id']}/export?format=xlsx",
                          headers=headers)

    assert response.status_code == 200
    assert response.headers.get('X-Export-Rows') == '3'


def test_export_guard_zero_means_unlimited(client, login, make_user,
                                           monkeypatch):
    """MAX_EXPORT_ROWS=0 表示不设上限（大规模迁移场景）。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table = client.post('/api/tables', json={
        'parent_id': _root_node(client, headers),
        'display_name': '导出不限',
        'fields': [{'display_name': '姓名', 'field_type': 'text'}],
    }, headers=headers).get_json()['table']
    for index in range(3):
        client.post(f"/api/tables/{table['id']}/rows",
                    json={'values': {'f_1': f'行{index}'}}, headers=headers)
    monkeypatch.setenv('MAX_EXPORT_ROWS', '0')

    response = client.get(f"/api/tables/{table['id']}/export?format=csv",
                          headers=headers)

    assert response.status_code == 200


def test_export_large_table_marks_slow_hint(client, login, make_user,
                                            monkeypatch):
    """超过提示阈值时响应头带 X-Export-Hint，供前端提示"请稍候"。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table = client.post('/api/tables', json={
        'parent_id': _root_node(client, headers),
        'display_name': '导出提示',
        'fields': [{'display_name': '姓名', 'field_type': 'text'}],
    }, headers=headers).get_json()['table']
    for index in range(3):
        client.post(f"/api/tables/{table['id']}/rows",
                    json={'values': {'f_1': f'行{index}'}}, headers=headers)
    monkeypatch.setenv('EXPORT_HINT_ROWS', '2')

    response = client.get(f"/api/tables/{table['id']}/export?format=csv",
                          headers=headers)

    assert response.status_code == 200
    hint = response.headers.get('X-Export-Hint', '')
    hint.encode('latin-1')
    assert response.headers.get('X-Export-Hint-Encoded') == '1'
    decoded = unquote(hint)
    assert '3 行' in decoded and '数据量较大' in decoded
