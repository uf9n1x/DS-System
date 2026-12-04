"""Task4 契约语义：403/404 分流、分页上限、附件路径校验（P11-005/011/013/017）。"""

import pytest

from backend.errors import ApiError
from backend.services.nodes import create_node, soft_delete_subtree
from backend.services.recycle_bin import (
    list_recycle_batches,
    purge_batch,
    restore_batch,
)
from backend.utils.params import parse_positive_int
from tests.helpers import create_node as build_node, grant


def _deleted_confidential_tree(db_session, admin):
    """构造一棵根节点保密的已删除树（批次根即保密节点）。"""
    root = build_node(db_session, '保密根', is_confidential=True)
    child = build_node(db_session, '内部子分类', parent=root)
    document = build_node(db_session, '内部资料', node_type='document',
                          parent=child)
    batch_id, _ = soft_delete_subtree(admin, root)
    db_session.commit()
    return root, child, document, batch_id


def _deleted_open_tree(db_session, admin):
    """构造一棵全开放的已删除树。"""
    root = build_node(db_session, '开放根')
    child = build_node(db_session, '子分类', parent=root)
    batch_id, _ = soft_delete_subtree(admin, root)
    db_session.commit()
    return root, child, batch_id


def test_recycle_confidential_batch_returns_404(db_session, make_user):
    """只触达保密子树（无 manage）的用户操作保密批次 → 404，不泄露存在性。"""
    admin = make_user('admin', role='admin')
    outsider = make_user('outsider')
    _, _, _, batch_id = _deleted_confidential_tree(db_session, admin)

    with pytest.raises(ApiError) as exc:
        restore_batch(outsider, batch_id)
    assert exc.value.status_code == 404
    assert '回收站条目不存在' in str(exc.value)


def test_recycle_forbidden_batch_returns_403(db_session, make_user):
    """可见但权限不足的批次 → 403。"""
    admin = make_user('admin', role='admin')
    viewer = make_user('viewer')
    root, _, batch_id = _deleted_open_tree(db_session, admin)
    grant(db_session, root, viewer.id, 'view')
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        restore_batch(viewer, batch_id)
    assert exc.value.status_code == 403


def test_recycle_unknown_batch_returns_404(db_session, make_user):
    """不存在的批次 → 404。"""
    admin = make_user('admin', role='admin')
    with pytest.raises(ApiError) as exc:
        purge_batch(admin, 'no-such-batch', '随便')
    assert exc.value.status_code == 404


def test_recycle_list_hides_confidential_and_forbidden(db_session, make_user):
    """列表只包含可 manage 的批次。"""
    admin = make_user('admin', role='admin')
    viewer = make_user('viewer')
    open_root, _, open_batch = _deleted_open_tree(db_session, admin)
    _deleted_confidential_tree(db_session, admin)
    grant(db_session, open_root, viewer.id, 'view')
    db_session.commit()

    batches, total = list_recycle_batches(viewer)

    assert total == 0
    assert batches == []


def test_review_request_by_non_manager_returns_403_not_404(
        db_session, make_user, client, login):
    """非管理员对不存在的申请 review → 403（先判权限，不泄露存在性）。"""
    admin = make_user('admin', role='admin')
    outsider = make_user('outsider')
    root = build_node(db_session, '开放根')
    grant(db_session, root, outsider.id, 'view')
    db_session.commit()

    headers = login(outsider)
    response = client.post(
        '/api/admin/access-requests/999999/review',
        json={'approve': True},
        headers=headers,
    )

    assert response.status_code == 403
    del admin


def test_page_size_over_limit_returns_400(client, login, make_user):
    """page_size 超过上限返回 400，不再静默截断。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)

    response = client.get('/api/admin/audit-logs?page_size=101', headers=headers)

    assert response.status_code == 400
    assert 'page_size' in response.get_json()['error']


def test_page_size_at_limit_returns_200(client, login, make_user):
    """page_size 恰好等于上限仍正常。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)

    response = client.get('/api/admin/audit-logs?page_size=100', headers=headers)

    assert response.status_code == 200


def test_parse_positive_int_strict_max_raises():
    """strict_max=True 时超限抛 400，默认仍静默截断（兼容旧调用）。"""
    assert parse_positive_int(500, 'page_size', 20, 200) == 200
    with pytest.raises(ApiError) as exc:
        parse_positive_int(500, 'page_size', 20, 200, strict_max=True)
    assert exc.value.status_code == 400
    assert parse_positive_int(200, 'page_size', 20, 200, strict_max=True) == 200


def test_attachment_download_rejects_wrong_row_id(db_session, make_user, client,
                                                  login, app):
    """附件不属于该行时下载 → 404。"""
    from backend.services.attachments import save_attachment
    from backend.services.tables import create_table, update_table_structure

    admin = make_user('admin', role='admin')
    parent = build_node(db_session, '根')
    meta = create_table(admin, parent.id, '表', '', [
        {'display_name': '附件', 'field_type': 'attachment'},
        {'display_name': '姓名', 'field_type': 'text'},
    ])
    db_session.commit()
    db_session.expire_all()
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    attachment = save_attachment(meta, field, 1, admin, b'x', 'a.txt')
    db_session.commit()

    headers = login(admin)
    response = client.get(
        f'/api/tables/{meta.id}/rows/999999/attachments/{attachment.id}/download',
        headers=headers,
    )

    assert response.status_code == 404
    del app
