"""认证相关路由。"""

import re

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..models.user import User
from ..services.audit import record_audit
from ..services.health import collect_health
from ..utils.auth import (
    create_jwt_token,
    get_current_user,
    hash_password,
    validate_password_strength,
    verify_password,
)

bp = Blueprint('auth', __name__, url_prefix='/api/auth')

EMAIL_PATTERN = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def _serialize_user(user):
    """
    把用户对象序列化为前端需要的字段。

    Args:
        user: User 实例。

    Returns:
        dict: 包含基础资料、强制改密标记与注册时间。
    """
    return {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'role': user.role,
        'status': user.status,
        'must_change_password': user.must_change_password,
        'created_at': user.created_at.isoformat() if user.created_at else None,
    }


@bp.route('/health', methods=['GET'], strict_slashes=False)
def health_check():
    """健康检查端点。"""
    report = collect_health()
    status_code = 200 if report['status'] == 'healthy' else 503
    return jsonify(report), status_code


@bp.route('/register', methods=['POST'], strict_slashes=False)
def register():
    """自助注册，落库状态固定为 pending。"""
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    email = (data.get('email') or '').strip() or None

    if not username:
        return jsonify({'error': '用户名不能为空'}), 400
    if len(username) > 50:
        return jsonify({'error': '用户名不能超过 50 个字符'}), 400
    try:
        validate_password_strength(password)
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({'error': '用户名已存在'}), 400
    if email and User.query.filter_by(email=email).first():
        return jsonify({'error': '邮箱已存在'}), 400

    user = User(
        username=username,
        password_hash=hash_password(password),
        email=email,
        role='user',
        status='pending',
    )
    db.session.add(user)
    db.session.flush()
    record_audit(
        'auth.register',
        target_type='user',
        target_id=user.id,
        target_name=user.username,
        user=user,
    )
    db.session.commit()
    return jsonify({
        'message': '注册成功，请等待管理员审核',
        'user': {'id': user.id, 'username': user.username, 'status': user.status},
    }), 201


@bp.route('/login', methods=['POST'], strict_slashes=False)
def login():
    """账号密码登录，待审核与停用账号拒绝。"""
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    user = User.query.filter_by(username=username).first()

    if not user or not verify_password(user.password_hash, password):
        record_audit(
            'auth.login_failed',
            target_type='user',
            target_name=username or None,
            detail={'reason': 'bad_credentials'},
        )
        db.session.commit()
        return jsonify({'error': '用户名或密码错误'}), 401
    if user.status == 'pending':
        return jsonify({'error': '账号待审核，请联系管理员'}), 403
    if user.status == 'disabled':
        return jsonify({'error': '账号已停用'}), 403

    access_token, token_identifier = create_jwt_token(user.id)
    user.jwt_token_identifier = token_identifier
    record_audit(
        'auth.login',
        target_type='user',
        target_id=user.id,
        target_name=user.username,
        user=user,
    )
    db.session.commit()
    return jsonify({
        'access_token': access_token,
        'user': {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'role': user.role,
            'status': user.status,
            'must_change_password': user.must_change_password,
        },
    }), 200


@bp.route('/logout', methods=['POST'], strict_slashes=False)
@jwt_required()
def logout():
    """登出并清除单点登录标识。"""
    user = get_current_user()
    user.jwt_token_identifier = None
    record_audit(
        'auth.logout',
        target_type='user',
        target_id=user.id,
        target_name=user.username,
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '登出成功'}), 200


@bp.route('/me', methods=['GET'], strict_slashes=False)
@jwt_required()
def get_current_user_info():
    """返回当前登录用户信息。"""
    user = get_current_user()
    return jsonify({'user': _serialize_user(user)}), 200


@bp.route('/me', methods=['PATCH'], strict_slashes=False)
@jwt_required()
def update_current_user_info():
    """用户自助修改个人资料，目前仅允许修改邮箱。"""
    user = get_current_user()
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': '请求体必须是对象'}), 400
    if 'email' not in data:
        return jsonify({'error': '缺少 email 字段'}), 400

    raw_email = data.get('email')
    if raw_email is None:
        email = None
    elif not isinstance(raw_email, str):
        return jsonify({'error': '邮箱必须是字符串'}), 400
    else:
        email = raw_email.strip() or None
    if email is not None:
        if len(email) > 100:
            return jsonify({'error': '邮箱不能超过 100 个字符'}), 400
        if not EMAIL_PATTERN.match(email):
            return jsonify({'error': '邮箱格式不正确'}), 400
        duplicated = User.query.filter(
            User.email == email,
            User.id != user.id,
        ).first()
        if duplicated:
            return jsonify({'error': '邮箱已存在'}), 400

    user.email = email
    record_audit(
        'auth.update_profile',
        target_type='user',
        target_id=user.id,
        target_name=user.username,
        detail={'fields': ['email']},
        user=user,
    )
    db.session.commit()
    return jsonify({'user': _serialize_user(user)}), 200


@bp.route('/change-password', methods=['POST'], strict_slashes=False)
@jwt_required()
def change_password():
    """用户修改自己的密码。"""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    old_password = data.get('old_password') or ''
    new_password = data.get('new_password') or ''

    if not verify_password(user.password_hash, old_password):
        return jsonify({'error': '原密码不正确'}), 400
    try:
        validate_password_strength(new_password)
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400

    user.password_hash = hash_password(new_password)
    user.must_change_password = False
    record_audit(
        'auth.change_password',
        target_type='user',
        target_id=user.id,
        target_name=user.username,
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '密码修改成功'}), 200
