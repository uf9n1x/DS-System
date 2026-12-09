"""附件落盘、清单、删除与随行清理测试。"""

import os

import pytest

from backend.utils.paths import get_upload_folder
from backend.errors import ApiError
from backend.models.attachment import Attachment
from backend.services.attachments import (
    attachment_dir,
    attachment_file,
    delete_attachment,
    list_row_attachments,
    purge_row_attachments,
    save_attachment,
)
from backend.services.table_rows import create_row, delete_row
from backend.services.tables import create_table, update_table_structure
from tests.helpers import create_node


def _stored_path(attachment):
    """按 stored_name 计算附件真实落盘路径。"""
    return os.path.join(get_upload_folder(), attachment.stored_name)


@pytest.fixture()
def table(app, db_session, make_user):
    """构造带附件字段的表与一行数据。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '材料表', '', [
        {'display_name': '姓名', 'field_type': 'text'},
    ])
    update_table_structure(admin, meta.id, {
        'version': meta.version,
        'add_fields': [{'display_name': '材料', 'field_type': 'attachment'}],
    })
    db_session.commit()
    db_session.expire_all()
    row = create_row(meta, admin, {'f_1': '张三'})
    db_session.commit()
    return meta, row, admin


def test_attachment_dir_matches_spec(app, db_session, table):
    """附件目录为 uploads/attachments/<meta>/<row>/<field>/。"""
    meta, row, _ = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')

    path = attachment_dir(meta, row['id'], field.id)

    assert path.replace('\\', '/').endswith(
        f'attachments/{meta.id}/{row["id"]}/{field.id}'
    )
    assert os.path.isdir(path)


def test_save_attachment_writes_file_and_record(app, db_session, table):
    """上传附件同时落盘与写清单。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')

    attachment = save_attachment(
        meta, field, row['id'], admin, b'hello world', '说明.txt', 'text/plain'
    )
    db_session.commit()

    assert attachment.filename == '说明.txt'
    assert attachment.size == 11
    assert attachment.mime == 'text/plain'
    assert os.path.exists(_stored_path(attachment))


def test_save_attachment_rejects_oversize(app, db_session, table, monkeypatch):
    """超过 100MB 返回 413。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    monkeypatch.setattr('backend.services.attachments.MAX_ATTACHMENT_SIZE', 5)

    with pytest.raises(ApiError) as exc:
        save_attachment(meta, field, row['id'], admin, b'123456', 'big.txt')

    assert exc.value.status_code == 413
    assert '100MB' in exc.value.message


def test_save_attachment_rejects_non_attachment_field(app, db_session, table):
    """非附件字段不能上传附件。"""
    meta, row, admin = table
    text_field = next(item for item in meta.fields if item.field_type == 'text')

    with pytest.raises(ApiError) as exc:
        save_attachment(meta, text_field, row['id'], admin, b'x', 'a.txt')
    assert exc.value.status_code == 400
    assert '附件字段' in exc.value.message


def test_list_row_attachments_groups_by_field(app, db_session, table):
    """附件列表按字段分组。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    save_attachment(meta, field, row['id'], admin, b'a', 'a.txt')
    save_attachment(meta, field, row['id'], admin, b'b', 'b.txt')
    db_session.commit()

    grouped = list_row_attachments(meta, row['id'])

    assert [item['filename'] for item in grouped[field.id]] == ['a.txt', 'b.txt']


def test_delete_attachment_removes_file_and_record(app, db_session, table):
    """删除附件同时删文件与记录。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    attachment = save_attachment(meta, field, row['id'], admin, b'a', 'a.txt')
    db_session.commit()
    path = _stored_path(attachment)
    assert os.path.exists(path)

    delete_attachment(meta, attachment.id, admin)
    db_session.commit()

    assert db_session.get(Attachment, attachment.id) is None
    assert not os.path.exists(path)


def test_delete_row_purges_attachments(app, db_session, table):
    """删除行时附件文件与记录一并清理。"""
    from backend.services.attachments import register_hooks

    register_hooks()
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    attachment = save_attachment(meta, field, row['id'], admin, b'a', 'a.txt')
    db_session.commit()
    path = _stored_path(attachment)

    delete_row(meta, admin, row['id'])
    db_session.commit()

    assert Attachment.query.filter_by(row_id=row['id']).count() == 0
    assert not os.path.exists(path)


def test_purge_row_attachments_returns_count(app, db_session, table):
    """批量清理返回删除的文件数。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    save_attachment(meta, field, row['id'], admin, b'a', 'a.txt')
    save_attachment(meta, field, row['id'], admin, b'b', 'b.txt')
    db_session.commit()

    assert purge_row_attachments(meta, row['id']) == 2
    db_session.commit()
    assert Attachment.query.filter_by(row_id=row['id']).count() == 0


def test_attachment_file_returns_path_for_viewer(app, db_session, table):
    """具备查看权限的用户可以取得附件真实路径。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    attachment = save_attachment(meta, field, row['id'], admin, b'hi', 'a.txt')
    db_session.commit()

    path = attachment_file(meta, attachment.id, admin)

    assert os.path.exists(path)
    assert path == _stored_path(attachment)


def test_attachment_file_rejects_other_table(app, db_session, table, make_user):
    """跨表读取附件应返回 404。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    attachment = save_attachment(meta, field, row['id'], admin, b'hi', 'a.txt')
    db_session.commit()
    other = make_user('other', role='admin')
    other_parent = create_node(db_session, '另一个项目')
    other_meta = create_table(other, other_parent.id, '另一张表', '', [
        {'display_name': '姓名', 'field_type': 'text'},
    ])
    db_session.commit()

    with pytest.raises(ApiError) as excinfo:
        attachment_file(other_meta, attachment.id, other)

    assert excinfo.value.status_code == 404
    assert excinfo.value.message == '附件不存在'


def test_download_attachment_endpoint_returns_file(
    client, login, db_session, table
):
    """附件下载接口返回文件内容。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    attachment = save_attachment(meta, field, row['id'], admin, b'hello', 'a.txt')
    db_session.commit()

    response = client.get(
        f'/api/tables/{meta.id}/rows/{row["id"]}/attachments/'
        f'{attachment.id}/download',
        headers=login(admin),
    )

    assert response.status_code == 200
    assert response.data == b'hello'


def test_chinese_attachment_download_ascii_fallback_not_empty(
    client, login, db_session, table
):
    """中文名附件下载的 ASCII 回退名不能为空主体。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    attachment = save_attachment(
        meta, field, row['id'], admin, b'hello', '中文附件.txt'
    )
    db_session.commit()

    response = client.get(
        f'/api/tables/{meta.id}/rows/{row["id"]}/attachments/'
        f'{attachment.id}/download',
        headers=login(admin),
    )

    disposition = response.headers['Content-Disposition']
    fallback = disposition.split('filename="', 1)[1].split('"', 1)[0]
    assert fallback
    assert fallback != '.txt'
    assert fallback.endswith('.txt')


@pytest.fixture()
def plain_table(app, db_session, make_user):
    """构造一张没有附件字段的表与一行数据。"""
    admin = make_user('plain_admin', role='admin')
    parent = create_node(db_session, '默认附件项目')
    meta = create_table(admin, parent.id, '无附件字段表', '', [
        {'display_name': '姓名', 'field_type': 'text'},
    ])
    db_session.commit()
    row = create_row(meta, admin, {'f_1': '李四'})
    db_session.commit()
    return meta, row, admin


def test_default_slot_saves_without_attachment_field(app, db_session, plain_table):
    """没有附件字段时，field=None 落默认槽位目录。"""
    meta, row, admin = plain_table

    attachment = save_attachment(
        meta, None, row['id'], admin, b'hello', '默认附件.txt', 'text/plain'
    )
    db_session.commit()

    assert attachment.field_id is None
    assert attachment.stored_name.replace('\\', '/').endswith(
        f'attachments/{meta.id}/{row["id"]}/default/'
        + attachment.stored_name.replace('\\', '/').rsplit('/', 1)[-1]
    )
    assert os.path.exists(_stored_path(attachment))


def test_list_row_attachments_keeps_default_slot(app, db_session, plain_table):
    """默认槽位以 None 为键返回。"""
    meta, row, admin = plain_table
    save_attachment(meta, None, row['id'], admin, b'a', 'a.txt')
    save_attachment(meta, None, row['id'], admin, b'b', 'b.txt')
    db_session.commit()

    grouped = list_row_attachments(meta, row['id'])

    assert [item['filename'] for item in grouped[None]] == ['a.txt', 'b.txt']


def test_row_payload_includes_default_attachments(app, db_session, plain_table):
    """行序列化在 _attachments 中返回默认槽位附件。"""
    from backend.services.table_rows import get_row

    meta, row, admin = plain_table
    save_attachment(meta, None, row['id'], admin, b'a', 'a.txt')
    db_session.commit()

    payload = get_row(meta, row['id'])

    assert [item['filename'] for item in payload['_attachments']] == ['a.txt']


def test_delete_attachment_field_moves_files_to_default_slot(
    app, db_session, table
):
    """删除附件字段时，其附件迁移到默认槽位而不是丢失。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    attachment = save_attachment(meta, field, row['id'], admin, b'a', 'a.txt')
    db_session.commit()

    update_table_structure(admin, meta.id, {
        'version': meta.version,
        'delete_field_ids': [field.id],
    })
    db_session.commit()
    db_session.expire_all()

    moved = db_session.get(Attachment, attachment.id)
    assert moved.field_id is None
    assert os.path.exists(_stored_path(moved))


def test_export_without_attachment_field_has_attachment_column(
    app, db_session, plain_table
):
    """没有附件字段时，导出末尾追加“附件”列。"""
    from backend.services.table_export import export_table

    meta, row, admin = plain_table
    save_attachment(meta, None, row['id'], admin, b'a', 'a.txt')
    db_session.commit()

    content, filename, mime = export_table(meta, admin, fmt='csv')
    text = content.decode('utf-8-sig')

    assert filename.endswith('.csv')
    assert text.splitlines()[0].endswith('附件')
    assert 'a.txt' in text
