"""访问申请提交、审批、自动授权与保密节点拒绝测试。"""

import pytest

from backend.errors import ApiError
from backend.extensions import db
from backend.models.acl import NodeAcl
from backend.services.access_requests import (
    list_my_requests,
    list_pending,
    review_request,
    submit_request,
)
from backend.services.acl import effective_permission
from tests.helpers import create_node, grant


def test_submit_request_creates_pending(db_session, make_user):
    """提交申请落库为 pending，并记录理由。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    node = create_node(db_session, '项目')

    request = submit_request(user, node.id, '需要查看项目资料')
    db_session.commit()

    assert request.status == 'pending'
    assert request.reason == '需要查看项目资料'
    assert request.user_id == user.id


def test_submit_requires_reason(db_session, make_user):
    """理由为空拒绝提交。"""
    user = make_user('bob')
    node = create_node(db_session, '项目')

    with pytest.raises(ApiError) as exc:
        submit_request(user, node.id, '   ')
    assert exc.value.status_code == 400
    assert '理由' in exc.value.message


def test_submit_rejects_when_already_has_permission(db_session, make_user):
    """已有 view 权限时不需要申请。"""
    user = make_user('bob')
    node = create_node(db_session, '项目')
    grant(db_session, node, user.id, 'view')
    db_session.flush()

    with pytest.raises(ApiError) as exc:
        submit_request(user, node.id, '想看看')
    assert exc.value.status_code == 409
    assert '已拥有' in exc.value.message


def test_submit_hides_confidential_node(db_session, make_user):
    """保密节点对无权限用户按不存在处理。"""
    user = make_user('bob')
    node = create_node(db_session, '密档', is_confidential=True)

    with pytest.raises(ApiError) as exc:
        submit_request(user, node.id, '想看')
    assert exc.value.status_code == 404
    assert exc.value.message == '节点不存在'


def test_submit_deduplicates_pending(db_session, make_user):
    """同一用户对同一节点只能有一条待审申请。"""
    user = make_user('bob')
    node = create_node(db_session, '项目')
    submit_request(user, node.id, '第一次')
    db_session.flush()

    with pytest.raises(ApiError) as exc:
        submit_request(user, node.id, '第二次')
    assert exc.value.status_code == 409
    assert '待审' in exc.value.message


def test_pending_list_scoped_to_manager(db_session, make_user):
    """待审列表只给节点 manage 或管理员。"""
    admin = make_user('admin', role='admin')
    manager = make_user('manager')
    outsider = make_user('outsider')
    node = create_node(db_session, '项目')
    grant(db_session, node, manager.id, 'manage')
    applicant = make_user('applicant')
    submit_request(applicant, node.id, '申请')
    db_session.commit()

    items, total = list_pending(manager)
    assert total == 1
    assert items[0].node_id == node.id

    _, admin_total = list_pending(admin)
    assert admin_total == 1

    with pytest.raises(ApiError) as exc:
        list_pending(outsider)
    assert exc.value.status_code == 403


def test_approve_grants_view_and_marks_reviewed(db_session, make_user):
    """批准后自动授予 view，状态变 approved。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    node = create_node(db_session, '项目')
    request = submit_request(user, node.id, '申请')
    db_session.commit()

    reviewed = review_request(admin, request.id, True, '同意')
    db_session.commit()

    assert reviewed.status == 'approved'
    assert reviewed.reviewed_by == admin.id
    assert effective_permission(user, node) == 'view'
    acl = NodeAcl.query.filter_by(
        node_id=node.id, principal_type='user', principal_id=user.id
    ).one()
    assert acl.permission == 'view'


def test_reject_does_not_grant(db_session, make_user):
    """驳回不产生授权。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    node = create_node(db_session, '项目')
    request = submit_request(user, node.id, '申请')
    db_session.commit()

    reviewed = review_request(admin, request.id, False, '理由不足')

    assert reviewed.status == 'rejected'
    assert effective_permission(user, node) is None


def test_review_twice_is_rejected(db_session, make_user):
    """已审申请不能重复审批。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    node = create_node(db_session, '项目')
    request = submit_request(user, node.id, '申请')
    db_session.commit()
    review_request(admin, request.id, True)
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        review_request(admin, request.id, False)
    assert exc.value.status_code == 409
    assert '已处理' in exc.value.message


def test_manager_can_review_own_subtree(db_session, make_user):
    """子树 manage 者可以审批该子树申请。"""
    admin = make_user('admin', role='admin')
    manager = make_user('manager')
    parent = create_node(db_session, '项目')
    child = create_node(db_session, '子项目', parent=parent)
    grant(db_session, parent, manager.id, 'manage')
    applicant = make_user('applicant')
    request = submit_request(applicant, child.id, '申请')
    db_session.commit()

    reviewed = review_request(manager, request.id, True)

    assert reviewed.status == 'approved'


def test_my_requests_returns_own_only(db_session, make_user):
    """我的申请只返回本人提交的记录。"""
    first = make_user('alice')
    second = make_user('bob')
    node = create_node(db_session, '项目')
    submit_request(first, node.id, 'A')
    submit_request(second, node.id, 'B')
    db_session.commit()

    items = list_my_requests(first)

    assert len(items) == 1
    assert items[0].user_id == first.id


def test_approve_access_request_records_acl_grant_audit(
    db_session, make_user
):
    """批准申请时补写 node.acl.grant 审计，并标注来源与申请 ID。"""
    from backend.models.audit import AuditLog

    admin = make_user('admin', role='admin')
    user = make_user('bob')
    node = create_node(db_session, '项目')
    request = submit_request(user, node.id, '申请')
    db_session.commit()

    review_request(admin, request.id, True, '同意')
    db_session.commit()

    grant_log = (
        AuditLog.query.filter_by(
            action='node.acl.grant',
            target_type='node',
            target_id=node.id,
        )
        .order_by(AuditLog.id.desc())
        .first()
    )
    assert grant_log is not None
    assert grant_log.detail['source'] == 'access_request'
    assert grant_log.detail['request_id'] == request.id
    assert grant_log.detail['permission'] == 'view'
