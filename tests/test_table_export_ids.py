"""选中行导出：ids 解析、筛选互斥、附件打包与行数响应头。"""

from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook

from backend.models.audit import AuditLog
from backend.models.table_meta import TableField
from backend.services.attachments import save_attachment
from backend.services.table_rows import create_row
from backend.services.tables import create_table, update_table_structure
from tests.helpers import create_node

MAX_ROW_ID = 2 ** 63 - 1


@pytest.fixture()
def export_data(app, db_session, make_user):
    """构造三行导出数据，供选中导出用例复用。"""
    admin = make_user('export_admin', role='admin')
    parent = create_node(db_session, '选中导出项目')
    meta = create_table(admin, parent.id, '选中导出表', '', [
        {'display_name': '姓名', 'field_type': 'text'},
        {'display_name': '年龄', 'field_type': 'int'},
    ])
    rows = [
        create_row(meta, admin, {'f_1': '张三', 'f_2': 30}),
        create_row(meta, admin, {'f_1': '李四', 'f_2': 20}),
        create_row(meta, admin, {'f_1': '王五', 'f_2': 10}),
    ]
    db_session.commit()
    return SimpleNamespace(admin=admin, meta=meta, rows=rows)


def _read_sheet(response):
    """
    解析接口返回的 xlsx，返回工作表与数据行。

    Args:
        response: Flask 测试客户端响应。

    Returns:
        tuple: (worksheet, list[tuple])。
    """
    sheet = load_workbook(BytesIO(response.data)).active
    data = list(sheet.iter_rows(min_row=2, values_only=True))
    return sheet, data


def _export_url(table_id):
    """返回导出接口地址。"""
    return f'/api/tables/{table_id}/export'


def test_ids_exports_only_selected_rows_in_sort_order(
    client, login, export_data
):
    """ids=1,3 只导出选中两行，并按 sort_by/sort_dir 排序。"""
    data = export_data
    first_id = data.rows[0]['id']
    third_id = data.rows[2]['id']

    response = client.get(
        _export_url(data.meta.id),
        query_string={
            'ids': f'{first_id},{third_id}',
            'sort_by': 'f_2',
            'sort_dir': 'desc',
            'format': 'xlsx',
        },
        headers=login(data.admin),
    )

    assert response.status_code == 200
    sheet, rows = _read_sheet(response)
    assert [cell.value for cell in sheet[1]][:2] == ['姓名', '年龄']
    assert sheet.max_row == 3
    assert rows == [('张三', 30, None), ('王五', 10, None)]


def test_ids_ignores_filters(client, login, export_data):
    """ids 与 f_ 同时出现时忽略筛选，并按 ids 模式写审计。"""
    data = export_data
    second_id = data.rows[1]['id']
    third_id = data.rows[2]['id']

    response = client.get(
        _export_url(data.meta.id),
        query_string={
            'ids': f'{second_id},{third_id}',
            'f_1': '张',
            'format': 'xlsx',
        },
        headers=login(data.admin),
    )

    assert response.status_code == 200
    _, rows = _read_sheet(response)
    assert [row[0] for row in rows] == ['李四', '王五']

    log = (
        AuditLog.query.filter_by(action='table.export')
        .order_by(AuditLog.id.desc())
        .first()
    )
    assert log.detail['row_ids'] == [second_id, third_id]
    assert log.detail['filters'] == {}


def test_ids_ignores_invalid_values(client, login, export_data):
    """非法 id（非整数、非正数、超出 BIGINT）逐个忽略，合法 id 保留。"""
    data = export_data
    first_id = data.rows[0]['id']
    third_id = data.rows[2]['id']

    response = client.get(
        _export_url(data.meta.id),
        query_string={
            'ids': (
                f'{first_id},abc,0,-2,{MAX_ROW_ID + 1},'
                f'{third_id}'
            ),
            'format': 'xlsx',
        },
        headers=login(data.admin),
    )

    assert response.status_code == 200
    _, rows = _read_sheet(response)
    assert [row[0] for row in rows] == ['张三', '王五']


@pytest.mark.parametrize('ids_value', ['abc', '', '0,-1,abc'])
def test_ids_all_invalid_returns_400(client, login, export_data, ids_value):
    """全部 id 无效或 ids 为空串时返回 400。"""
    data = export_data

    response = client.get(
        _export_url(data.meta.id),
        query_string={'ids': ids_value, 'format': 'xlsx'},
        headers=login(data.admin),
    )

    assert response.status_code == 400


@pytest.mark.parametrize('query', [
    'ids[]=1&ids[]=2',
    'ids%5B%5D=1&ids%5B%5D=2',
])
def test_ids_array_form_is_rejected_not_whole_table(
    client, login, export_data, query
):
    """
    数组形式 ids[] 必须显式 400，不能静默退化成整表导出。

    历史缺陷：axios 默认把数组序列化为 `ids[]=1&ids[]=2`，路由只识别精确的
    `ids` 键，于是忽略参数并导出全部行，用户会误以为"导出选中"失效。
    """
    data = export_data

    response = client.get(
        f'{_export_url(data.meta.id)}?format=xlsx&{query}',
        headers=login(data.admin),
    )

    assert response.status_code == 400
    assert 'ids' in response.get_json()['error']


def test_ids_over_5000_returns_400(client, login, export_data):
    """去重后超过 5000 个 id 时返回 400。"""
    data = export_data
    ids_value = ','.join(str(index) for index in range(1, 5002))

    response = client.get(
        _export_url(data.meta.id),
        query_string={'ids': ids_value, 'format': 'xlsx'},
        headers=login(data.admin),
    )

    assert response.status_code == 400


def test_ids_zip_only_contains_selected_row_attachments(
    client, login, db_session, export_data
):
    """include_attachments=true 时 ZIP 只打包选中行的附件。"""
    data = export_data
    update_table_structure(data.admin, data.meta.id, {
        'version': data.meta.version,
        'add_fields': [{'display_name': '材料', 'field_type': 'attachment'}],
    })
    db_session.expire_all()
    field = TableField.query.filter_by(
        table_meta_id=data.meta.id, field_type='attachment'
    ).one()
    selected_id = data.rows[0]['id']
    unselected_id = data.rows[1]['id']
    save_attachment(
        data.meta, field, selected_id, data.admin, b'selected', 'a.txt'
    )
    save_attachment(
        data.meta, field, unselected_id, data.admin, b'unselected', 'b.txt'
    )
    db_session.commit()

    response = client.get(
        _export_url(data.meta.id),
        query_string={
            'ids': str(selected_id),
            'include_attachments': 'true',
            'format': 'xlsx',
        },
        headers=login(data.admin),
    )

    assert response.status_code == 200
    with ZipFile(BytesIO(response.data)) as archive:
        names = archive.namelist()
    assert f'row_{selected_id}/a.txt' in names
    assert all(not name.startswith(f'row_{unselected_id}/') for name in names)


def test_export_rows_header_matches_actual_rows(client, login, export_data):
    """X-Export-Rows 在选中模式与整表模式下都等于实际导出行数。"""
    data = export_data
    selected_ids = f'{data.rows[0]["id"]},{data.rows[2]["id"]}'

    selected = client.get(
        _export_url(data.meta.id),
        query_string={'ids': selected_ids, 'format': 'xlsx'},
        headers=login(data.admin),
    )
    full = client.get(
        _export_url(data.meta.id),
        query_string={'format': 'xlsx'},
        headers=login(data.admin),
    )

    assert selected.status_code == 200
    assert selected.headers['X-Export-Rows'] == '2'
    assert full.status_code == 200
    assert full.headers['X-Export-Rows'] == '3'


def test_ids_deduplicates_repeated_values(client, login, export_data):
    """重复 ids 去重后每行只导出一次。"""
    data = export_data
    first_id = data.rows[0]['id']
    second_id = data.rows[1]['id']

    response = client.get(
        _export_url(data.meta.id),
        query_string={
            'ids': f'{first_id},{first_id},{second_id}',
            'format': 'xlsx',
        },
        headers=login(data.admin),
    )

    assert response.status_code == 200
    sheet, rows = _read_sheet(response)
    assert sheet.max_row == 3
    assert [row[0] for row in rows] == ['张三', '李四']

