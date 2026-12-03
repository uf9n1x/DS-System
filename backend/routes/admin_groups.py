"""管理员用户组接口。"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models.user_group import UserGroup
from ..services.audit import record_audit
from ..services.groups import (
    create_group,
    delete_group,
    list_groups,
    replace_members,
    update_group,
)
from ..utils.auth import get_current_user

bp = Blueprint('admin_groups', __name__, url_prefix='/api/admin/groups')


def _require_admin():
    """返回当前管理员，非管理员抛 403。"""
    user = get_current_user()
    if user.role != 'admin':
        raise ApiError('只有管理员可以管理用户组', 403)
    return user


def _group_payload(group):
    """序列化单个组。"""
    item = next(
        (row for row in list_groups() if row['id'] == group.id), None
    )
    return item or {'id': group.id, 'name': group.name, 'member_count': 0}


@bp.route('', methods=['GET'], strict_slashes=False)
@jwt_required()
def get_groups():
    """列出全部用户组。"""
    _require_admin()
    return jsonify({'groups': list_groups()}), 200


@bp.route('', methods=['POST'], strict_slashes=False)
@jwt_required()
def post_group():
    """创建用户组。"""
    admin = _require_admin()
    data = request.get_json(silent=True) or {}
    group = create_group(data.get('name'), data.get('description', ''))
    record_audit(
        'group.create',
        target_type='group',
        target_id=group.id,
        target_name=group.name,
        user=admin,
    )
    db.session.commit()
    return jsonify({'group': _group_payload(group)}), 201


@bp.route('/<int:group_id>', methods=['PUT'], strict_slashes=False)
@jwt_required()
def put_group(group_id):
    """更新组名、说明或成员。"""
    admin = _require_admin()
    group = db.session.get(UserGroup, group_id)
    if group is None:
        raise ApiError('用户组不存在', 404)
    data = request.get_json(silent=True) or {}
    update_group(group, data.get('name'), data.get('description'))
    if 'member_ids' in data:
        replace_members(group, data.get('member_ids') or [])
    record_audit(
        'group.update',
        target_type='group',
        target_id=group.id,
        target_name=group.name,
        detail={'fields': sorted(data.keys())},
        user=admin,
    )
    db.session.commit()
    return jsonify({'group': _group_payload(group)}), 200


@bp.route('/<int:group_id>', methods=['DELETE'], strict_slashes=False)
@jwt_required()
def remove_group(group_id):
    """删除用户组。"""
    admin = _require_admin()
    group = db.session.get(UserGroup, group_id)
    if group is None:
        raise ApiError('用户组不存在', 404)
    name = group.name
    delete_group(group)
    record_audit(
        'group.delete',
        target_type='group',
        target_id=group_id,
        target_name=name,
        user=admin,
    )
    db.session.commit()
    return jsonify({'message': '用户组已删除'}), 200
