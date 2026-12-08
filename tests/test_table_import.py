"""Excel/CSV 导入、类型推断与错误报告测试。"""

from io import BytesIO
from urllib.parse import unquote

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


# ── Task9：导入越界值不再 500（用户报「数据导入 → 服务器内部错误」）──────────────

def _make_table(client, admin_headers, name, fields):
    """建一个资料表，返回表 ID。"""
    node = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': f'{name}-根',
    }, headers=admin_headers)
    assert node.status_code == 201, node.get_json()
    table = client.post('/api/tables', json={
        'parent_id': node.get_json()['node']['id'],
        'display_name': name,
        'fields': fields,
    }, headers=admin_headers)
    assert table.status_code == 201, table.get_json()
    return table.get_json()['table']['id']


def _import_csv(client, headers, table_id, text):
    """以 CSV 导入指定文本。"""
    return client.post(
        f'/api/tables/{table_id}/rows/import',
        data={'file': (BytesIO(text.encode('utf-8-sig')), 'data.csv')},
        headers=headers,
        content_type='multipart/form-data',
    )


def test_import_int_beyond_bigint_returns_400(client, login, make_user):
    """整数超出 BIGINT 范围 → 400 中文提示，而不是 500。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, '越界整数', [
        {'display_name': '数量', 'field_type': 'int'},
    ])

    response = _import_csv(
        client, headers, table_id, '数量\n99999999999999999999\n'
    )

    assert response.status_code == 400
    message = response.get_json()['error']
    assert '整数' in message and '范围' in message


def test_import_int_beyond_bigint_reports_row_and_column(client, login,
                                                         make_user):
    """越界整数的错误必须定位到行与列，便于用户改文件。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, '越界整数定位', [
        {'display_name': '数量', 'field_type': 'int'},
    ])

    response = _import_csv(
        client, headers, table_id, '数量\n1\n99999999999999999999\n'
    )

    assert response.status_code == 400
    errors = response.get_json()['detail']['errors']
    assert len(errors) == 1
    assert errors[0]['row'] == 3
    assert errors[0]['column'] == '数量'
    assert '范围' in errors[0]['reason']


def test_import_decimal_beyond_range_returns_400(client, login, make_user):
    """小数超出 DECIMAL(18,4) 范围 → 400，而不是 500。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, '越界小数', [
        {'display_name': '金额', 'field_type': 'decimal'},
    ])

    response = _import_csv(
        client, headers, table_id, '金额\n1234567890123456789\n'
    )

    assert response.status_code == 400
    assert '数值' in response.get_json()['error']


def test_import_zero_padded_int_is_accepted(client, login, make_user):
    """带前导零的整数（Excel 常见）必须正常导入，不误判越界。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, '前导零', [
        {'display_name': '编号', 'field_type': 'int'},
    ])

    response = _import_csv(client, headers, table_id, '编号\n000123\n')

    assert response.status_code == 200
    assert response.get_json()['imported'] == 1


def test_import_large_decimal_at_boundary_is_accepted(client, login,
                                                      make_user):
    """刚好落在 DECIMAL(18,4) 边界内的值必须能导入。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, '边界小数', [
        {'display_name': '金额', 'field_type': 'decimal'},
    ])

    response = _import_csv(
        client, headers, table_id, '金额\n99999999999999.9999\n'
    )

    assert response.status_code == 200
    assert response.get_json()['imported'] == 1


def test_import_into_existing_decimal_table_is_idempotent(client, login,
                                                          make_user):
    """向已有小数数据的表再次导入不得因二次序列化返回 500。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, '二次导入小数', [
        {'display_name': '金额', 'field_type': 'decimal'},
    ])

    first = _import_csv(client, headers, table_id, '金额\n1234.5000\n')
    assert first.status_code == 200

    second = _import_csv(client, headers, table_id, '金额\n88.2500\n')
    assert second.status_code == 200, second.get_json()
    assert second.get_json()['imported'] == 1


# ── Task9：导入模板下载（用户要求「先下载当前表的模板，带表头」）────────────────

def test_download_template_xlsx_has_exact_headers(client, login, make_user):
    """xlsx 模板的表头必须与当前表字段完全一致，且无数据行。"""
    from io import BytesIO as _BytesIO

    from openpyxl import load_workbook

    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, '模板表', [
        {'display_name': '姓名', 'field_type': 'text'},
        {'display_name': '数量', 'field_type': 'int'},
        {'display_name': '日期', 'field_type': 'date'},
    ])

    response = client.get(f'/api/tables/{table_id}/template?format=xlsx',
                          headers=headers)

    assert response.status_code == 200
    assert 'spreadsheetml' in response.headers['Content-Type']
    workbook = load_workbook(_BytesIO(response.data))
    sheet = workbook.worksheets[0]
    first_row = [cell.value for cell in next(sheet.iter_rows(max_row=1))]
    assert first_row == ['姓名', '数量', '日期']
    assert sheet.max_row == 1, '默认模板不应含数据行'


def test_download_template_csv_has_bom_for_excel(client, login, make_user):
    """CSV 模板带 UTF-8 BOM，双击用 Excel 打开中文不乱码。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, '模板CSV', [
        {'display_name': '姓名', 'field_type': 'text'},
    ])

    response = client.get(f'/api/tables/{table_id}/template?format=csv',
                          headers=headers)

    assert response.status_code == 200
    assert response.data.startswith(b'\xef\xbb\xbf')
    assert '姓名' in response.data.decode('utf-8-sig')


def test_download_template_with_sample_row(client, login, make_user):
    """带示例行时，示例值必须能被同一张表导入成功（自证模板可用）。"""
    from io import BytesIO as _BytesIO

    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, '模板示例', [
        {'display_name': '姓名', 'field_type': 'text'},
        {'display_name': '数量', 'field_type': 'int'},
        {'display_name': '日期', 'field_type': 'date'},
        {'display_name': '是否启用', 'field_type': 'bool'},
    ])

    template = client.get(
        f'/api/tables/{table_id}/template?format=xlsx&sample=1',
        headers=headers,
    )
    assert template.status_code == 200

    imported = client.post(
        f'/api/tables/{table_id}/rows/import',
        data={'file': (_BytesIO(template.data), 'template.xlsx')},
        headers=headers,
        content_type='multipart/form-data',
    )

    assert imported.status_code == 200, imported.get_json()
    assert imported.get_json()['imported'] == 1


def test_download_template_marks_attachment_column(client, login, make_user):
    """
    附件列保留表头（导入时忽略该列），但必须通过响应头给出可读提示。

    不能把提示写进文件内容：CSV 里多一行会被当成数据行导入，
    Excel 里多加一行同样会污染数据。因此用 `X-Template-Note` 传递。
    """
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, '模板附件', [
        {'display_name': '名称', 'field_type': 'text'},
        {'display_name': '附件', 'field_type': 'attachment'},
    ])

    response = client.get(f'/api/tables/{table_id}/template?format=csv',
                          headers=headers)

    assert response.status_code == 200
    text = response.data.decode('utf-8-sig')
    assert '名称' in text and '附件' in text
    note = response.headers.get('X-Template-Note', '')
    note.encode('latin-1')
    assert response.headers.get('X-Template-Note-Encoded') == '1'
    decoded = unquote(note)
    assert '附件' in decoded and '页面单独上传' in decoded


def test_download_template_requires_edit(client, login, make_user):
    """只读用户不能下载模板（模板是导出入参，与导入同级）。"""
    admin = make_user('admin', role='admin')
    admin_headers = login(admin)
    viewer = make_user('viewer')
    table_id = _make_table(client, admin_headers, '模板权限', [
        {'display_name': '姓名', 'field_type': 'text'},
    ])
    node_id = client.get(f'/api/tables/{table_id}', headers=admin_headers
                         ).get_json()['table']['node_id']
    client.post(f'/api/nodes/{node_id}/acl', json={
        'principal_type': 'user', 'principal_id': viewer.id,
        'permission': 'view',
    }, headers=admin_headers)

    response = client.get(f'/api/tables/{table_id}/template',
                          headers=login(viewer))

    assert response.status_code == 403


def test_download_template_unknown_table_returns_404(client, login, make_user):
    """不存在的表 → 404。"""
    admin = make_user('admin', role='admin')
    response = client.get('/api/tables/999999/template',
                          headers=login(admin))
    assert response.status_code == 404


# ── Task10：编码探测 / 公式单元格 / 多 sheet（Task9 登记的遗留项）──────────────

def test_import_gbk_csv_is_detected(client, login, make_user):
    """GBK 编码的 CSV 必须能导入（国内 Excel 另存为 CSV 默认就是 GBK）。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, 'GBK表', [
        {'display_name': '姓名', 'field_type': 'text'},
        {'display_name': '数量', 'field_type': 'int'},
    ])

    response = client.post(
        f'/api/tables/{table_id}/rows/import',
        data={'file': (BytesIO('姓名,数量\n张三,3\n'.encode('gbk')), 'gbk.csv')},
        headers=headers,
        content_type='multipart/form-data',
    )

    assert response.status_code == 200, response.get_json()
    assert response.get_json()['imported'] == 1


def test_import_gbk_csv_reports_headers_correctly(client, login, make_user):
    """GBK 文件的表头必须按 GBK 解码，否则会误报「缺少列」。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, 'GBK表头', [
        {'display_name': '备注', 'field_type': 'text'},
    ])

    response = client.post(
        f'/api/tables/{table_id}/rows/import',
        data={'file': (BytesIO('备注\n说明文字\n'.encode('gbk')), 'gbk2.csv')},
        headers=headers,
        content_type='multipart/form-data',
    )

    assert response.status_code == 200, response.get_json()


def test_import_utf8_csv_still_works_after_encoding_change(client, login,
                                                           make_user):
    """加入编码探测后，UTF-8（含 BOM）仍必须正常解析。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, 'UTF8回归', [
        {'display_name': '姓名', 'field_type': 'text'},
    ])

    response = client.post(
        f'/api/tables/{table_id}/rows/import',
        data={'file': (BytesIO('姓名\n李四\n'.encode('utf-8')), 'u8.csv')},
        headers=headers,
        content_type='multipart/form-data',
    )

    assert response.status_code == 200, response.get_json()


def test_import_xlsx_formula_cell_warns_instead_of_silently_skipping(
        client, login, make_user):
    """公式单元格无缓存值时，必须明确提示，而不是静默丢行。"""
    from openpyxl import Workbook

    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, '公式表', [
        {'display_name': '数量', 'field_type': 'int'},
    ])

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(['数量'])
    sheet.append(['=1+1'])
    buffer = BytesIO()
    workbook.save(buffer)

    response = client.post(
        f'/api/tables/{table_id}/rows/import',
        data={'file': (BytesIO(buffer.getvalue()), 'formula.xlsx')},
        headers=headers,
        content_type='multipart/form-data',
    )

    assert response.status_code == 400
    message = response.get_json()['error']
    assert '公式' in message


def test_import_xlsx_reads_first_sheet_by_default(client, login, make_user):
    """多 sheet 文件默认读第一个 sheet，并在响应里说明选中的 sheet 名。"""
    from openpyxl import Workbook

    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, '多sheet', [
        {'display_name': '姓名', 'field_type': 'text'},
    ])

    workbook = Workbook()
    first = workbook.active
    first.title = '人员'
    first.append(['姓名'])
    first.append(['第一表的人'])
    second = workbook.create_sheet('其他')
    second.append(['姓名'])
    second.append(['第二表的人'])
    buffer = BytesIO()
    workbook.save(buffer)

    response = client.post(
        f'/api/tables/{table_id}/rows/import',
        data={'file': (BytesIO(buffer.getvalue()), 'multi.xlsx')},
        headers=headers,
        content_type='multipart/form-data',
    )

    assert response.status_code == 200, response.get_json()
    payload = response.get_json()
    assert payload['imported'] == 1
    assert payload['sheet'] == '人员'


def test_import_xlsx_can_select_sheet_by_name(client, login, make_user):
    """指定 sheet 名时读取该 sheet（否则用户只能拿到第一张）。"""
    from openpyxl import Workbook

    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, '选sheet', [
        {'display_name': '姓名', 'field_type': 'text'},
    ])

    workbook = Workbook()
    first = workbook.active
    first.title = '人员'
    first.append(['姓名'])
    first.append(['第一表的人'])
    second = workbook.create_sheet('其他')
    second.append(['姓名'])
    second.append(['第二表甲'])
    second.append(['第二表乙'])
    buffer = BytesIO()
    workbook.save(buffer)

    response = client.post(
        f'/api/tables/{table_id}/rows/import',
        data={
            'file': (BytesIO(buffer.getvalue()), 'multi.xlsx'),
            'sheet': '其他',
        },
        headers=headers,
        content_type='multipart/form-data',
    )

    assert response.status_code == 200, response.get_json()
    # 第一张表只有 1 行、第二张 2 行：用行数区分"到底读了哪张"
    assert response.get_json()['imported'] == 2
    assert response.get_json()['sheet'] == '其他' 


def test_import_unknown_sheet_returns_400_with_available_names(
        client, login, make_user):
    """指定不存在的 sheet 时返回 400，并列出可用 sheet 名。"""
    from openpyxl import Workbook

    admin = make_user('admin', role='admin')
    headers = login(admin)
    table_id = _make_table(client, headers, '错误sheet', [
        {'display_name': '姓名', 'field_type': 'text'},
    ])

    workbook = Workbook()
    workbook.active.title = '人员'
    workbook.active.append(['姓名'])
    buffer = BytesIO()
    workbook.save(buffer)

    response = client.post(
        f'/api/tables/{table_id}/rows/import',
        data={
            'file': (BytesIO(buffer.getvalue()), 'multi.xlsx'),
            'sheet': '不存在',
        },
        headers=headers,
        content_type='multipart/form-data',
    )

    assert response.status_code == 400
    message = response.get_json()['error']
    assert '人员' in message
