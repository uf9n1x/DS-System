"""管理员备份接口。"""

import os

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..extensions import db
from ..services.audit import record_audit
from ..services.backup import create_backup, list_backups, prune_old_backups
from ..utils.auth import get_current_user

bp = Blueprint('admin_backup', __name__, url_prefix='/api/admin/backup')


def _require_admin():
    """返回当前管理员，非管理员抛 403。"""
    user = get_current_user()
    if user.role != 'admin':
        raise ApiError('只有管理员可以管理备份', 403)
    return user


@bp.route('', methods=['GET'], strict_slashes=False)
@jwt_required()
def get_backups():
    """列出已有备份。"""
    _require_admin()
    return jsonify({'backups': list_backups()}), 200


@bp.route('', methods=['POST'], strict_slashes=False)
@jwt_required()
def trigger_backup():
    """立即执行一次备份。"""
    user = _require_admin()
    path = create_backup()
    prune_old_backups()
    record_audit(
        'backup.create',
        target_type='backup',
        target_name=os.path.basename(path),
        detail={'size': os.path.getsize(path)},
        user=user,
    )
    db.session.commit()
    return jsonify({
        'backup': {
            'name': os.path.basename(path),
            'size': os.path.getsize(path),
        },
    }), 201
