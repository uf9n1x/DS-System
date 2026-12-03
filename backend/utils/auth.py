"""
认证工具函数
"""

import re
from datetime import timedelta

from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import create_access_token, get_jwt_identity
from flask import g
from ..config import JWT_ACCESS_TOKEN_EXPIRES
from ..models.user import User
from ..extensions import db
from ..errors import ApiError


def validate_password_strength(password):
    """
    校验密码强度。

    Args:
        password: 原始密码。

    Raises:
        ValueError: 长度不足 8 位，或未同时包含字母与数字。
    """
    if not password or len(password) < 8:
        raise ValueError('密码至少 8 位，且必须同时包含字母和数字')
    if not re.search(r'[A-Za-z]', password) or not re.search(r'\d', password):
        raise ValueError('密码至少 8 位，且必须同时包含字母和数字')

def hash_password(password):
    """
    对密码进行哈希处理
    
    Args:
        password: 原始密码
    
    Returns:
        哈希后的密码
    """
    return generate_password_hash(password)

def verify_password(password_hash, password):
    """
    验证密码是否匹配
    
    Args:
        password_hash: 哈希后的密码
        password: 原始密码
    
    Returns:
        bool: 密码是否匹配
    """
    return check_password_hash(password_hash, password)

def create_jwt_token(user_id):
    """
    创建JWT访问令牌
    
    Args:
        user_id: 用户ID
    
    Returns:
        tuple: (JWT访问令牌, 唯一的令牌标识符)
    """
    import uuid
    # 生成唯一的令牌标识符
    token_identifier = str(uuid.uuid4())
    
    # 创建带有额外声明的JWT令牌
    access_token = create_access_token(
        identity=str(user_id),  # 确保user_id是字符串类型
        expires_delta=timedelta(seconds=JWT_ACCESS_TOKEN_EXPIRES),
        additional_claims={
            'token_identifier': token_identifier  # 添加令牌标识符到JWT声明中
        }
    )
    
    return access_token, token_identifier


def get_current_user():
    """
    获取当前 JWT 用户，并在请求内缓存。

    Returns:
        User: 当前登录用户。

    Raises:
        ApiError: 身份缺失或用户不存在。
    """
    identity = get_jwt_identity()
    if not identity:
        raise ApiError('用户不存在', 401)
    if g.get('current_user_identity') != identity:
        user = db.session.get(User, int(identity))
        if user is None:
            raise ApiError('用户不存在', 401)
        g.current_user = user
        g.current_user_identity = identity
    return g.current_user
