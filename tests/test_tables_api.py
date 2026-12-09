"""资料表接口端到端测试。"""

import base64
from io import BytesIO

from openpyxl import Workbook

from backend.models.attachment import Attachment


def _xlsx(rows):
    """生成测试用 xlsx 字节。"""
    workbook = Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _create_table(client, headers, parent_id, name='人员表'):
    """通过接口建表并返回元数据。"""
    response = client.post('/api/tables', json={
        'parent_id': parent_id,
        'display_name': name,
        'description': '基础信息',
        'fields': [
            {'display_name': '姓名', 'field_type': 'text', 'is_required': True},
            {'display_name': '年龄', 'field_type': 'int'},
        ],
    }, headers=headers)
    assert response.status_code == 201, response.get_json()
    return response.get_json()['table']


def _create_category(client, headers, name):
    """通过接口建分类。"""
    response = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': name,
    }, headers=headers)
    assert response.status_code == 201
    return response.get_json()['node']


def test_table_crud_flow(client, login, make_user):
    """建表、查元数据、增改删行闭环。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'])

    detail = client.get(f"/api/tables/{table['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.get_json()['table']['fields'][0]['display_name'] == '姓名'

    created = client.post(f"/api/tables/{table['id']}/rows", json={
        'values': {'f_1': '张三', 'f_2': 30},
    }, headers=headers)
    assert created.status_code == 201
    row = created.get_json()['row']

    listed = client.get(f"/api/tables/{table['id']}/rows?page=1&page_size=10",
                        headers=headers)
    assert listed.get_json()['total'] == 1

    updated = client.put(
        f"/api/tables/{table['id']}/rows/{row['id']}",
        json={'values': {'f_1': '张三丰'}, 'version': row['_version']},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.get_json()['row']['f_1'] == '张三丰'

    deleted = client.delete(
        f"/api/tables/{table['id']}/rows/{row['id']}", headers=headers
    )
    assert deleted.status_code == 200


def test_rows_accept_page_size_500(client, login, make_user):
    """行列表允许每页 500 条，超过 500 仍返回 400。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '分页项目')
    table = _create_table(client, headers, category['id'])

    response = client.get(
        f"/api/tables/{table['id']}/rows?page=1&page_size=500",
        headers=headers,
    )
    assert response.status_code == 200
    assert response.get_json()['page_size'] == 500

    oversized = client.get(
        f"/api/tables/{table['id']}/rows?page=1&page_size=501",
        headers=headers,
    )
    assert oversized.status_code == 400


def test_row_conflict_returns_409(client, login, make_user):
    """版本冲突返回 409 与冲突详情。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'])
    row = client.post(f"/api/tables/{table['id']}/rows", json={
        'values': {'f_1': '张三'},
    }, headers=headers).get_json()['row']
    client.put(
        f"/api/tables/{table['id']}/rows/{row['id']}",
        json={'values': {'f_1': 'A'}, 'version': row['_version']},
        headers=headers,
    )

    response = client.put(
        f"/api/tables/{table['id']}/rows/{row['id']}",
        json={'values': {'f_1': 'B'}, 'version': row['_version']},
        headers=headers,
    )

    assert response.status_code == 409
    assert response.get_json()['detail']['conflict']['username'] == 'admin'


def test_view_user_cannot_write_rows(client, login, make_user):
    """view 权限用户只能读，不能增删改。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    category = _create_category(client, admin_headers, '项目')
    table = _create_table(client, admin_headers, category['id'])
    client.post(f"/api/nodes/{category['id']}/acl", json={
        'principal_type': 'user', 'principal_id': user.id, 'permission': 'view',
    }, headers=admin_headers)

    headers = login(user)
    assert client.get(f"/api/tables/{table['id']}/rows",
                      headers=headers).status_code == 200
    denied = client.post(f"/api/tables/{table['id']}/rows", json={
        'values': {'f_1': '越权'},
    }, headers=headers)
    assert denied.status_code == 403
    assert '权限' in denied.get_json()['error']


def test_structure_update_requires_version(client, login, make_user):
    """改结构必须带正确版本。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'])

    stale = client.put(f"/api/tables/{table['id']}", json={
        'version': table['version'] + 3,
        'add_fields': [{'display_name': '备注', 'field_type': 'text'}],
    }, headers=headers)
    assert stale.status_code == 409

    ok = client.put(f"/api/tables/{table['id']}", json={
        'version': table['version'],
        'add_fields': [{'display_name': '备注', 'field_type': 'text'}],
    }, headers=headers)
    assert ok.status_code == 200
    assert ok.get_json()['table']['version'] == table['version'] + 1


def test_import_preview_and_commit(client, login, make_user):
    """导入建表先预览列类型，再确认建表。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    data = _xlsx([['姓名', '年龄'], ['张三', 30]])

    preview = client.post('/api/tables/import?mode=preview', data={
        'file': (BytesIO(data), 'demo.xlsx'),
    }, headers=headers, content_type='multipart/form-data')
    assert preview.status_code == 200
    assert preview.get_json()['columns'][1]['field_type'] == 'int'

    commit = client.post('/api/tables/import', data={
        'file': (BytesIO(data), 'demo.xlsx'),
        'parent_id': str(category['id']),
        'display_name': '导入表',
    }, headers=headers, content_type='multipart/form-data')
    assert commit.status_code == 201
    assert commit.get_json()['imported'] == 1


def test_import_rows_error_returns_report(client, login, make_user):
    """导入校验失败返回 400、行级错误与可下载报告。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'])
    data = _xlsx([['姓名', '年龄'], ['张三', 'abc']])

    response = client.post(
        f"/api/tables/{table['id']}/rows/import",
        data={'file': (BytesIO(data), 'demo.xlsx')},
        headers=headers,
        content_type='multipart/form-data',
    )

    assert response.status_code == 400
    detail = response.get_json()['detail']
    assert detail['errors'][0]['column'] == '年龄'
    assert detail['report']
    assert base64.b64decode(detail['report'])[:4] == b'PK\x03\x04'


def test_export_endpoint_streams_file(client, login, make_user):
    """导出返回带文件名的二进制响应。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'])
    client.post(f"/api/tables/{table['id']}/rows", json={
        'values': {'f_1': '张三'},
    }, headers=headers)

    response = client.get(
        f"/api/tables/{table['id']}/export?format=xlsx", headers=headers
    )

    assert response.status_code == 200
    assert 'spreadsheetml' in response.mimetype
    assert 'attachment' in response.headers['Content-Disposition']


def test_export_endpoint_header_is_ascii_safe(client, login, make_user):
    """中文表名导出时响应头必须可被 latin-1 编码，避免 WSGI 写响应失败。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'], name='人员信息表')

    response = client.get(
        f"/api/tables/{table['id']}/export?format=xlsx", headers=headers
    )

    disposition = response.headers['Content-Disposition']
    assert disposition.encode('latin-1')
    assert "filename*=UTF-8''" in disposition


def test_attachment_upload_and_delete(client, login, make_user, db_session):
    """附件上传后可列出并删除。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'])
    client.put(f"/api/tables/{table['id']}", json={
        'version': table['version'],
        'add_fields': [{'display_name': '材料', 'field_type': 'attachment'}],
    }, headers=headers)
    detail = client.get(f"/api/tables/{table['id']}", headers=headers).get_json()['table']
    field = next(item for item in detail['fields'] if item['field_type'] == 'attachment')
    row = client.post(f"/api/tables/{table['id']}/rows", json={
        'values': {'f_1': '张三'},
    }, headers=headers).get_json()['row']

    uploaded = client.post(
        f"/api/tables/{table['id']}/rows/{row['id']}/attachments",
        data={'field_id': str(field['id']), 'file': (BytesIO(b'hello'), 'a.txt')},
        headers=headers,
        content_type='multipart/form-data',
    )
    assert uploaded.status_code == 201
    attachment = uploaded.get_json()['attachment']

    deleted = client.delete(
        f"/api/tables/{table['id']}/rows/{row['id']}/attachments/{attachment['id']}",
        headers=headers,
    )
    assert deleted.status_code == 200
    db_session.expire_all()
    assert db_session.get(Attachment, attachment['id']) is None


def test_attachment_upload_without_field_uses_default_slot(
    client, login, make_user, db_session
):
    """没有附件字段时，不传 field_id 也能上传到默认槽位。"""
    admin = make_user('defaultslot', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '默认附件项目')
    table = _create_table(client, headers, category['id'])
    row = client.post(f"/api/tables/{table['id']}/rows", json={
        'values': {'f_1': '李四'},
    }, headers=headers).get_json()['row']

    uploaded = client.post(
        f"/api/tables/{table['id']}/rows/{row['id']}/attachments",
        data={'file': (BytesIO(b'hello'), 'default.txt')},
        headers=headers,
        content_type='multipart/form-data',
    )

    assert uploaded.status_code == 201
    attachment = uploaded.get_json()['attachment']
    assert attachment['field_id'] is None

    listed = client.get(
        f"/api/tables/{table['id']}/rows/{row['id']}/attachments",
        headers=headers,
    ).get_json()['attachments']
    assert listed['default'][0]['filename'] == 'default.txt'

    rows = client.get(
        f"/api/tables/{table['id']}/rows", headers=headers,
    ).get_json()['rows']
    target = next(item for item in rows if item['id'] == row['id'])
    assert target['_attachments'][0]['filename'] == 'default.txt'


def test_delete_table_soft_deletes_and_purge_removes_physical(
    client, login, make_user, db_session
):
    """删表进回收站，彻底删除时物理表一并移除。"""
    from sqlalchemy import inspect

    from backend.extensions import db
    from backend.models.table_meta import TableMeta

    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'])

    deleted = client.delete(f"/api/tables/{table['id']}", headers=headers)
    assert deleted.status_code == 200
    batch_id = deleted.get_json()['batch_id']

    purge = client.delete(
        f"/api/recycle-bin/{batch_id}",
        json={'confirm_name': '人员表'},
        headers=headers,
    )
    assert purge.status_code == 200

    engine = db.engines['data']
    assert table['physical_name'] not in inspect(engine).get_table_names()
    db_session.expire_all()
    assert db_session.get(TableMeta, table['id']) is None


def test_non_admin_cannot_create_root_table(client, login, make_user):
    """普通用户不能直接在根层建表。"""
    user = make_user('bob')
    headers = login(user)

    response = client.post('/api/tables', json={
        'parent_id': None,
        'display_name': '越权表',
        'fields': [{'display_name': 'A', 'field_type': 'text'}],
    }, headers=headers)

    # 根层建表直接被参数校验拒绝（400），不是权限判定；此处断言精确状态码
    # 与中文文案，避免 `in (403, 400)` 这种区间断言掩盖语义漂移。
    assert response.status_code == 400
    assert '分类' in response.get_json()['error']


def test_purge_table_removes_attachment_files(
    client, login, make_user, db_session
):
    """彻底删除资料表后，附件记录与磁盘文件都不存在。"""
    import os

    from backend.utils.paths import get_upload_folder
    from backend.models.attachment import Attachment

    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '附件项目')
    table = _create_table(client, headers, category['id'])
    client.put(f"/api/tables/{table['id']}", json={
        'version': table['version'],
        'add_fields': [{'display_name': '材料', 'field_type': 'attachment'}],
    }, headers=headers)
    detail = client.get(
        f"/api/tables/{table['id']}", headers=headers
    ).get_json()['table']
    field = next(
        item for item in detail['fields'] if item['field_type'] == 'attachment'
    )
    row = client.post(f"/api/tables/{table['id']}/rows", json={
        'values': {'f_1': '张三'},
    }, headers=headers).get_json()['row']
    uploaded = client.post(
        f"/api/tables/{table['id']}/rows/{row['id']}/attachments",
        data={
            'field_id': str(field['id']),
            'file': (BytesIO(b'hello'), '附件.txt'),
        },
        headers=headers,
        content_type='multipart/form-data',
    )
    assert uploaded.status_code == 201, uploaded.get_json()
    attachment = uploaded.get_json()['attachment']
    db_session.expire_all()
    stored = db_session.get(Attachment, attachment['id'])
    path = os.path.join(get_upload_folder(), stored.stored_name)
    assert os.path.exists(path)

    deleted = client.delete(f"/api/tables/{table['id']}", headers=headers)
    batch_id = deleted.get_json()['batch_id']
    purged = client.delete(
        f"/api/recycle-bin/{batch_id}",
        json={'confirm_name': '人员表'},
        headers=headers,
    )

    assert purged.status_code == 200
    db_session.expire_all()
    assert db_session.get(Attachment, attachment['id']) is None
    assert not os.path.exists(path)
