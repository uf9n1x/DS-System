"""附件落盘、清单、删除与随行清理测试。"""

import os

import pytest

from backend.config import UPLOAD_FOLDER
from backend.errors import ApiError
from backend.models.attachment import Attachment
from backend.services.attachments import (
    attachment_dir,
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
    return os.path.join(UPLOAD_FOLDER, attachment.stored_name)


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


def test_save_attachment_rejects_non_attachment_field(app, db_session, table):
    """非附件字段不能上传附件。"""
    meta, row, admin = table
    text_field = next(item for item in meta.fields if item.field_type == 'text')

    with pytest.raises(ApiError):
        save_attachment(meta, text_field, row['id'], admin, b'x', 'a.txt')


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
