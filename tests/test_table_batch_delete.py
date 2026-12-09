"""资料表行批量删除接口测试。"""

import logging
import os

import pytest

from backend.models.attachment import Attachment
from backend.models.audit import AuditLog
from backend.services.attachments import save_attachment
from backend.services.table_rows import ROW_DELETE_HOOKS, create_row, list_rows
from backend.services.tables import create_table
from backend.utils.paths import get_upload_folder
from tests.helpers import create_node, grant


def _stored_path(attachment):
    """按 stored_name 计算附件真实落盘路径。"""
    return os.path.join(get_upload_folder(), attachment.stored_name)


def _make_table(db_session, admin, name='批量表'):
    """构造带文本与附件字段的表，返回分类节点与元数据。"""
    parent = create_node(db_session, f'{name}分类')
    meta = create_table(admin, parent.id, name, '', [
        {'display_name': '姓名', 'field_type': 'text'},
        {'display_name': '材料', 'field_type': 'attachment'},
    ])
    db_session.flush()
    return parent, meta


def _attachment_field(meta):
    """取表中的附件字段定义。"""
    return next(item for item in meta.fields if item.field_type == 'attachment')


def test_batch_delete_two_rows_purges_attachments(
    client, login, db_session, make_user
):
    """删除两行时同时清理默认槽位与附件字段的附件。"""
    admin = make_user('batch_admin', role='admin')
    _, meta = _make_table(db_session, admin)
    field = _attachment_field(meta)
    rows = [
        create_row(meta, admin, {'f_1': '张三'}),
        create_row(meta, admin, {'f_1': '李四'}),
        create_row(meta, admin, {'f_1': '王五'}),
    ]
    first, second = rows[0]['id'], rows[1]['id']
    default_attachment = save_attachment(
        meta, None, first, admin, b'default', '默认.txt'
    )
    field_attachment_one = save_attachment(
        meta, field, first, admin, b'field-1', '材料1.txt'
    )
    field_attachment_two = save_attachment(
        meta, field, second, admin, b'field-2', '材料2.txt'
    )
    db_session.commit()
    paths = [
        _stored_path(item)
        for item in (
            default_attachment, field_attachment_one, field_attachment_two
        )
    ]
    assert all(os.path.exists(path) for path in paths)

    headers = login(admin)
    response = client.post(
        f'/api/tables/{meta.id}/rows/batch-delete',
        json={'ids': [first, second]},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.get_json() == {
        'deleted_rows': 2,
        'deleted_attachments': 3,
        'missing': [],
    }
    assert Attachment.query.filter(
        Attachment.row_id.in_([first, second])
    ).count() == 0
    assert not any(os.path.exists(path) for path in paths)
    _, total = list_rows(meta)
    assert total == 1
    db_session.expire_all()
    assert meta.row_count == 1


def test_batch_delete_mixed_ids_returns_missing(
    client, login, db_session, make_user
):
    """混合存在与不存在的 id：missing 按请求顺序返回。"""
    admin = make_user('batch_admin', role='admin')
    _, meta = _make_table(db_session, admin, '混合表')
    rows = [
        create_row(meta, admin, {'f_1': '甲'}),
        create_row(meta, admin, {'f_1': '乙'}),
    ]
    db_session.commit()

    headers = login(admin)
    response = client.post(
        f'/api/tables/{meta.id}/rows/batch-delete',
        json={'ids': [999999, rows[1]['id'], 888888]},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.get_json() == {
        'deleted_rows': 1,
        'deleted_attachments': 0,
        'missing': [999999, 888888],
    }
    _, total = list_rows(meta)
    assert total == 1
    db_session.expire_all()
    assert meta.row_count == 1


@pytest.mark.parametrize('payload', [
    {},
    {'ids': []},
    {'ids': 'not-a-list'},
    {'ids': ['1']},
    {'ids': [True]},
    {'ids': [0]},
    {'ids': [-3]},
    {'ids': [1.5]},
    {'ids': list(range(1, 502))},
    {'ids': [1] * 501},
    {'ids': [9223372036854775808]},
])
def test_batch_delete_invalid_ids_returns_400(
    client, login, db_session, make_user, payload
):
    """空 ids、超上限、非法值统一返回 400。"""
    admin = make_user('batch_admin', role='admin')
    _, meta = _make_table(db_session, admin, '校验表')
    db_session.commit()

    headers = login(admin)
    response = client.post(
        f'/api/tables/{meta.id}/rows/batch-delete',
        json=payload,
        headers=headers,
    )

    assert response.status_code == 400
    assert 'error' in response.get_json()


@pytest.mark.parametrize('payload', [[1], 'x'])
def test_batch_delete_non_object_body_returns_400(
    client, login, db_session, make_user, payload
):
    """请求体不是 JSON 对象时返回 400 而不是 500。"""
    admin = make_user('batch_admin', role='admin')
    _, meta = _make_table(db_session, admin, '非对象表')
    db_session.commit()

    response = client.post(
        f'/api/tables/{meta.id}/rows/batch-delete',
        json=payload,
        headers=login(admin),
    )

    assert response.status_code == 400
    assert 'error' in response.get_json()


def test_batch_delete_requires_edit_permission(
    client, login, db_session, make_user
):
    """仅具备 view 权限的用户不能批量删除。"""
    admin = make_user('batch_admin', role='admin')
    viewer = make_user('batch_viewer')
    parent, meta = _make_table(db_session, admin, '权限表')
    row = create_row(meta, admin, {'f_1': '只读'})
    db_session.flush()
    grant(db_session, parent, viewer.id, 'view')
    db_session.commit()

    headers = login(viewer)
    response = client.post(
        f'/api/tables/{meta.id}/rows/batch-delete',
        json={'ids': [row['id']]},
        headers=headers,
    )

    assert response.status_code == 403
    assert list_rows(meta)[1] == 1


def test_batch_delete_writes_audit_log(client, login, db_session, make_user):
    """批量删除写入可查询的审计日志。"""
    admin = make_user('batch_admin', role='admin')
    _, meta = _make_table(db_session, admin, '审计表')
    field = _attachment_field(meta)
    rows = [
        create_row(meta, admin, {'f_1': '甲'}),
        create_row(meta, admin, {'f_1': '乙'}),
    ]
    save_attachment(meta, field, rows[0]['id'], admin, b'a', 'a.txt')
    save_attachment(meta, field, rows[0]['id'], admin, b'b', 'b.txt')
    db_session.commit()

    headers = login(admin)
    response = client.post(
        f'/api/tables/{meta.id}/rows/batch-delete',
        json={'ids': [rows[0]['id'], rows[1]['id']]},
        headers=headers,
    )

    assert response.status_code == 200
    log = AuditLog.query.filter_by(action='table.row.batch_delete').one()
    assert log.target_type == 'table'
    assert log.target_id == meta.id
    assert log.detail['requested'] == 2
    assert log.detail['requested_unique'] == 2
    assert log.detail['deleted_rows'] == 2
    assert log.detail['deleted_attachments'] == 2


def test_batch_delete_deduplicates_ids(client, login, db_session, make_user):
    """重复 id 只删除一次，附件也只计一次。"""
    admin = make_user('batch_admin', role='admin')
    _, meta = _make_table(db_session, admin, '去重表')
    field = _attachment_field(meta)
    rows = [
        create_row(meta, admin, {'f_1': '甲'}),
        create_row(meta, admin, {'f_1': '乙'}),
    ]
    save_attachment(meta, field, rows[0]['id'], admin, b'a', 'a.txt')
    db_session.commit()

    headers = login(admin)
    response = client.post(
        f'/api/tables/{meta.id}/rows/batch-delete',
        json={'ids': [
            rows[0]['id'], rows[0]['id'], rows[1]['id'], rows[1]['id'],
        ]},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.get_json() == {
        'deleted_rows': 2,
        'deleted_attachments': 1,
        'missing': [],
    }
    _, total = list_rows(meta)
    assert total == 0
    db_session.expire_all()
    assert meta.row_count == 0


def test_batch_delete_hook_failure_still_succeeds(
    client, login, db_session, make_user, caplog
):
    """单个清理钩子异常不得阻断删除、计数与审计。"""
    admin = make_user('batch_admin', role='admin')
    _, meta = _make_table(db_session, admin, '钩子失败表')
    field = _attachment_field(meta)
    rows = [
        create_row(meta, admin, {'f_1': '甲'}),
        create_row(meta, admin, {'f_1': '乙'}),
    ]
    attachment = save_attachment(
        meta, field, rows[0]['id'], admin, b'a', 'a.txt'
    )
    db_session.commit()
    path = _stored_path(attachment)

    def _boom(table_meta, row_id):
        """模拟附件清理钩子崩溃。"""
        raise RuntimeError(f'boom-{row_id}')

    ROW_DELETE_HOOKS.append(_boom)
    try:
        with caplog.at_level(logging.WARNING):
            response = client.post(
                f'/api/tables/{meta.id}/rows/batch-delete',
                json={'ids': [rows[0]['id'], rows[1]['id']]},
                headers=login(admin),
            )
    finally:
        ROW_DELETE_HOOKS.remove(_boom)

    assert response.status_code == 200
    assert response.get_json() == {
        'deleted_rows': 2,
        'deleted_attachments': 1,
        'missing': [],
    }
    assert Attachment.query.filter(
        Attachment.row_id.in_([rows[0]['id'], rows[1]['id']])
    ).count() == 0
    assert not os.path.exists(path)
    db_session.expire_all()
    assert meta.row_count == 0
    log = AuditLog.query.filter_by(action='table.row.batch_delete').one()
    assert log.detail['deleted_rows'] == 2
    assert str(rows[0]['id']) in caplog.text
    assert 'boom' in caplog.text


def test_batch_delete_second_call_is_noop(
    client, login, db_session, make_user
):
    """同一批 id 连续删除两次，第二次不再删除也不递减计数。"""
    admin = make_user('batch_admin', role='admin')
    _, meta = _make_table(db_session, admin, '重复调用表')
    rows = [
        create_row(meta, admin, {'f_1': '甲'}),
        create_row(meta, admin, {'f_1': '乙'}),
    ]
    db_session.commit()
    ids = [rows[0]['id'], rows[1]['id']]
    headers = login(admin)

    first = client.post(
        f'/api/tables/{meta.id}/rows/batch-delete',
        json={'ids': ids},
        headers=headers,
    )
    second = client.post(
        f'/api/tables/{meta.id}/rows/batch-delete',
        json={'ids': ids},
        headers=headers,
    )

    assert first.status_code == 200
    assert first.get_json()['deleted_rows'] == 2
    assert second.status_code == 200
    assert second.get_json() == {
        'deleted_rows': 0,
        'deleted_attachments': 0,
        'missing': ids,
    }
    db_session.expire_all()
    assert meta.row_count == 0
    logs = (
        AuditLog.query.filter_by(action='table.row.batch_delete')
        .order_by(AuditLog.id.asc())
        .all()
    )
    assert [item.detail['deleted_rows'] for item in logs] == [2, 0]
