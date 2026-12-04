"""访问申请：提交、待审列表与审批。"""

from datetime import datetime

from ..errors import ApiError
from ..extensions import db
from ..models.access_request import AccessRequest
from ..models.acl import NodeAcl
from ..models.node import Node
from .acl import (
    effective_permission,
    effective_permission_map,
    group_ids_for,
    is_hidden_by_confidential,
    permission_at_least,
)
from ..utils.params import parse_positive_int


def submit_request(user, node_id, reason):
    """
    提交访问申请。

    Args:
        user: 申请人。
        node_id: 目标节点。
        reason: 申请理由，必填。

    Returns:
        AccessRequest: 新申请。
    """
    reason = (reason or '').strip()
    if not reason:
        raise ApiError('申请理由不能为空')
    if len(reason) > 1000:
        raise ApiError('申请理由不能超过 1000 个字符')

    node = db.session.get(Node, int(node_id))
    if node is None or node.deleted_at is not None:
        raise ApiError('节点不存在', 404)
    permission = effective_permission(user, node)
    if permission is None and is_hidden_by_confidential(node):
        raise ApiError('节点不存在', 404)
    if permission is not None:
        raise ApiError('已拥有该节点的访问权限，无需申请', 409)

    pending = AccessRequest.query.filter_by(
        node_id=node.id, user_id=user.id, status='pending'
    ).first()
    if pending:
        raise ApiError('已有待审申请，请等待审批', 409)

    request = AccessRequest(
        node_id=node.id,
        user_id=user.id,
        reason=reason,
        status='pending',
    )
    db.session.add(request)
    db.session.flush()
    return request


def _manageable_nodes(user):
    """返回用户具备 manage 权限的节点 ID 集合，管理员返回 None。"""
    if user.role == 'admin':
        return None
    nodes = Node.query.filter(Node.deleted_at.is_(None)).all()
    permissions = effective_permission_map(user, nodes)
    return {
        node.id for node in nodes
        if permission_at_least(permissions.get(node.id), 'manage')
    }


def list_pending(user, page=1, page_size=20):
    """
    列出待审申请，按用户权限裁剪。

    Args:
        user: 当前用户。
        page: 页码。
        page_size: 每页条数。

    Returns:
        tuple[list[AccessRequest], int]: 申请与总数。
    """
    page = parse_positive_int(page, 'page')
    page_size = parse_positive_int(
        page_size, 'page_size', 20, 100, strict_max=True
    )
    query = AccessRequest.query.filter_by(status='pending')
    manageable = _manageable_nodes(user)
    if manageable is not None:
        if not manageable:
            raise ApiError('没有可审批的节点权限', 403)
        query = query.filter(AccessRequest.node_id.in_(list(manageable)))
    total = query.count()
    items = (
        query.order_by(AccessRequest.created_at.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def list_my_requests(user):
    """
    列出当前用户提交的申请。

    Args:
        user: 当前用户。

    Returns:
        list[AccessRequest]: 按时间倒序的申请。
    """
    return (
        AccessRequest.query.filter_by(user_id=user.id)
        .order_by(AccessRequest.created_at.desc())
        .all()
    )


def _assert_reviewer_scope(user):
    """
    粗粒度审批资格门控：非管理员必须至少 manage 过一个节点。

    这是存在性校验之前的快速拒绝，避免“对任意 ID 都返回 404”变成枚举信号。

    Args:
        user: 当前用户。

    Raises:
        ApiError: 用户在任何节点上都没有 manage 权限时返回 403。
    """
    managed = db.session.query(NodeAcl.id).filter(
        NodeAcl.principal_type == 'user',
        NodeAcl.principal_id == user.id,
        NodeAcl.permission == 'manage',
    ).first()
    if managed is None:
        group_ids = group_ids_for(user.id)
        if group_ids:
            managed = db.session.query(NodeAcl.id).filter(
                NodeAcl.principal_type == 'group',
                NodeAcl.principal_id.in_(group_ids),
                NodeAcl.permission == 'manage',
            ).first()
    if managed is None:
        raise ApiError('没有审批该申请的权限', 403)


def review_request(user, request_id, approve, comment=''):
    """
    审批申请；批准时自动授予 view。

    Args:
        user: 审批人。
        request_id: 申请主键。
        approve: True 批准，False 驳回。
        comment: 审批意见。

    Returns:
        AccessRequest: 已审申请。
    """
    # 非管理员先判权限、再判存在性：否则可通过 404/403 差异枚举申请 ID
    # （阶段十二 Task4 / P11-011）。
    if user.role != 'admin':
        _assert_reviewer_scope(user)

    request = db.session.get(AccessRequest, int(request_id))
    if request is None:
        raise ApiError('申请不存在', 404)
    if request.status != 'pending':
        raise ApiError('该申请已处理', 409)

    node = db.session.get(Node, request.node_id)
    if node is None or node.deleted_at is not None:
        raise ApiError('节点已不存在', 404)
    if user.role != 'admin':
        permission = effective_permission(user, node)
        if not permission_at_least(permission, 'manage'):
            raise ApiError('没有审批该申请的权限', 403)

    request.status = 'approved' if approve else 'rejected'
    request.reviewed_by = user.id
    request.reviewed_at = datetime.now()
    request.review_comment = (comment or '').strip()[:255] or None

    if approve:
        acl = NodeAcl.query.filter_by(
            node_id=node.id,
            principal_type='user',
            principal_id=request.user_id,
        ).first()
        if acl is None:
            db.session.add(NodeAcl(
                node_id=node.id,
                principal_type='user',
                principal_id=request.user_id,
                permission='view',
                granted_by=user.id,
            ))
        elif not permission_at_least(acl.permission, 'view'):
            acl.permission = 'view'
            acl.granted_by = user.id
        from .audit import record_audit

        record_audit(
            'node.acl.grant',
            target_type='node',
            target_id=node.id,
            target_name=node.name,
            detail={
                'principal_type': 'user',
                'principal_id': request.user_id,
                'permission': 'view',
                'source': 'access_request',
                'request_id': request.id,
            },
            user=user,
        )
    db.session.flush()

    from .notifications import notify

    if approve:
        notify(
            request.user_id,
            'access_approved',
            '访问申请已批准',
            f'你对“{node.name}”的访问申请已批准，已授予查看权限。',
            f'/category/{node.id}',
        )
    else:
        notify(
            request.user_id,
            'access_rejected',
            '访问申请被驳回',
            request.review_comment or f'你对“{node.name}”的访问申请被驳回。',
            f'/category/{node.id}',
        )
    return request
