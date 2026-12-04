"""访问申请与审批接口。"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models.node import Node
from ..models.user import User
from ..services.access_requests import (
    list_my_requests,
    list_pending,
    review_request,
    submit_request,
)
from ..services.audit import record_audit
from ..utils.auth import get_current_user

bp = Blueprint('access_requests', __name__, url_prefix='/api')


@bp.route(
    '/nodes/<int:node_id>/access-requests',
    methods=['POST'],
    strict_slashes=False,
)
@jwt_required()
def create_request(node_id):
    """提交访问申请。"""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    item = submit_request(user, node_id, data.get('reason'))
    record_audit(
        'access_request.submit',
        target_type='node',
        target_id=node_id,
        target_name=None,
        detail={'request_id': item.id},
        user=user,
    )
    db.session.commit()
    return jsonify({'request': item.to_dict()}), 201


@bp.route('/access-requests/mine', methods=['GET'], strict_slashes=False)
@jwt_required()
def my_requests():
    """查看我提交的申请。"""
    user = get_current_user()
    payload = []
    for item in list_my_requests(user):
        node = db.session.get(Node, item.node_id)
        data = item.to_dict()
        data['node_name'] = node.name if node else None
        payload.append(data)
    return jsonify({'requests': payload}), 200


@bp.route('/admin/access-requests', methods=['GET'], strict_slashes=False)
@jwt_required()
def pending_requests():
    """待审申请列表。"""
    user = get_current_user()
    items, total = list_pending(
        user,
        page=request.args.get('page', 1),
        page_size=request.args.get('page_size', 20),
    )
    payload = []
    for item in items:
        node = db.session.get(Node, item.node_id)
        applicant = db.session.get(User, item.user_id)
        data = item.to_dict()
        data['node_name'] = node.name if node else None
        data['node_type'] = node.node_type if node else None
        data['username'] = applicant.username if applicant else None
        payload.append(data)
    return jsonify({'requests': payload, 'total': total}), 200


@bp.route(
    '/admin/access-requests/<int:request_id>/review',
    methods=['POST'],
    strict_slashes=False,
)
@jwt_required()
def review(request_id):
    """批准或驳回申请。"""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    if 'approve' not in data:
        raise ApiError('缺少 approve 参数')
    item = review_request(
        user, request_id, bool(data['approve']), data.get('comment', '')
    )
    record_audit(
        'access_request.review',
        target_type='node',
        target_id=item.node_id,
        target_name=None,
        detail={
            'request_id': item.id,
            'status': item.status,
            'comment': item.review_comment,
        },
        user=user,
    )
    db.session.commit()
    return jsonify({'request': item.to_dict()}), 200
