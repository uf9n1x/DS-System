"""站内通知接口。"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..services.notifications import (
    list_notifications,
    mark_all_read,
    mark_read,
)
from ..utils.auth import get_current_user

bp = Blueprint('notifications', __name__, url_prefix='/api/notifications')


@bp.route('', methods=['GET'], strict_slashes=False)
@jwt_required()
def get_notifications():
    """列出当前用户通知与未读数。"""
    user = get_current_user()
    items, total, unread = list_notifications(
        user,
        unread_only=request.args.get('unread') == 'true',
        page=request.args.get('page', 1),
        page_size=request.args.get('page_size', 20),
    )
    return jsonify({
        'notifications': [item.to_dict() for item in items],
        'total': total,
        'unread': unread,
    }), 200


@bp.route('/<int:notification_id>/read', methods=['POST'], strict_slashes=False)
@jwt_required()
def read_notification(notification_id):
    """标记单条通知已读。"""
    user = get_current_user()
    item = mark_read(user, notification_id)
    db.session.commit()
    return jsonify({'notification': item.to_dict()}), 200


@bp.route('/read-all', methods=['POST'], strict_slashes=False)
@jwt_required()
def read_all():
    """全部标记已读。"""
    user = get_current_user()
    updated = mark_all_read(user)
    db.session.commit()
    return jsonify({'updated': updated}), 200
