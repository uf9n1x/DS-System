"""管理员用户管理接口。"""

import secrets

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models.user import User
from ..services.audit import record_audit
from ..utils.auth import (
    get_current_user,
    hash_password,
    validate_password_strength,
)

bp = Blueprint('admin_users', __name__, url_prefix='/api/admin/users')


def _require_admin():
    """返回当前管理员，非管理员抛 403。"""
    user = get_current_user()
    if user.role != 'admin':
        raise ApiError('只有管理员可以管理用户', 403)
    return user


@bp.route('', methods=['GET'], strict_slashes=False)
@jwt_required()
def list_users():
    """管理员查看全部用户。"""
    _require_admin()
    users = User.query.order_by(User.id.asc()).all()
    return jsonify({'users': [{
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'role': user.role,
        'status': user.status,
        'must_change_password': user.must_change_password,
        'created_at': user.created_at.isoformat(),
    } for user in users]}), 200


@bp.route('', methods=['POST'], strict_slashes=False)
@jwt_required()
def create_user():
    """管理员直接创建账号。"""
    admin = _require_admin()
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    email = (data.get('email') or '').strip() or None

    if not username:
        return jsonify({'error': '用户名不能为空'}), 400
    try:
        validate_password_strength(password)
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({'error': '用户名已存在'}), 400

    user = User(
        username=username,
        password_hash=hash_password(password),
        email=email,
        role=data.get('role', 'user'),
        status='active',
    )
    db.session.add(user)
    db.session.flush()
    record_audit(
        'user.create',
        target_type='user',
        target_id=user.id,
        target_name=user.username,
        user=admin,
    )
    db.session.commit()
    return jsonify({'user': {'id': user.id, 'username': user.username}}), 201


@bp.route('/<int:user_id>', methods=['PUT'], strict_slashes=False)
@jwt_required()
def update_user(user_id):
    """审核、停用、启用、改角色或重置密码。"""
    admin = _require_admin()
    target = db.session.get(User, user_id)
    if target is None:
        return jsonify({'error': '用户不存在'}), 404

    data = request.get_json(silent=True) or {}
    temporary_password = None
    if 'status' in data:
        if data['status'] not in ('pending', 'active', 'disabled'):
            return jsonify({'error': '账号状态不合法'}), 400
        target.status = data['status']
        if target.status != 'active':
            target.jwt_token_identifier = None
    if 'role' in data:
        if data['role'] not in ('admin', 'user'):
            return jsonify({'error': '角色不合法'}), 400
        target.role = data['role']
    if data.get('reset_password'):
        temporary_password = f'Tmp{secrets.randbelow(900000) + 100000}ab'
        target.password_hash = hash_password(temporary_password)
        target.must_change_password = True
        target.jwt_token_identifier = None

    record_audit(
        'user.update',
        target_type='user',
        target_id=target.id,
        target_name=target.username,
        detail={'fields': sorted(data.keys())},
        user=admin,
    )
    db.session.commit()
    payload = {'message': '用户信息已更新'}
    if temporary_password:
        payload['temporary_password'] = temporary_password
    return jsonify(payload), 200
