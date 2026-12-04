"""审计日志查询接口。"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..services.audit import parse_datetime, query_audit_logs
from ..utils.params import parse_positive_int
from ..utils.auth import get_current_user

bp = Blueprint('audit', __name__, url_prefix='/api/admin/audit-logs')


@bp.route('', methods=['GET'], strict_slashes=False)
@jwt_required()
def list_audit_logs():
    """管理员分页查询审计日志。"""
    user = get_current_user()
    if user.role != 'admin':
        return jsonify({'error': '只有管理员可以查看审计日志'}), 403

    page = parse_positive_int(request.args.get('page'), 'page')
    page_size = parse_positive_int(
        request.args.get('page_size'), 'page_size', 20, 100, strict_max=True
    )
    items, total = query_audit_logs(
        page=page,
        page_size=page_size,
        action=request.args.get('action'),
        target_type=request.args.get('target_type'),
        user_id=request.args.get('user_id'),
        start=parse_datetime(request.args.get('start')),
        end=parse_datetime(request.args.get('end')),
    )
    return jsonify({
        'total': total,
        'page': page,
        'page_size': page_size,
        'items': [{
            'id': item.id,
            'user_id': item.user_id,
            'username': item.username,
            'action': item.action,
            'target_type': item.target_type,
            'target_id': item.target_id,
            'target_name': item.target_name,
            'detail': item.detail,
            'ip': item.ip,
            'created_at': item.created_at.isoformat(),
        } for item in items],
    }), 200
