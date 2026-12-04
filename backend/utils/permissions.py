"""节点级权限装饰器。"""

from functools import wraps

from flask import g
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models.node import Node
from ..services.acl import assert_node_visible
from .auth import get_current_user


def require_node_permission(required, node_arg='node_id'):
    """
    要求当前用户对路由参数中的节点至少具备指定权限。

    Args:
        required: view/edit/manage。
        node_arg: 路由参数名，默认 node_id。

    Returns:
        function: 装饰器。
    """

    def decorator(func):
        """包装视图函数，在进入前完成节点权限校验。"""
        @wraps(func)
        @jwt_required()
        def wrapper(*args, **kwargs):
            """解析节点并按 view/edit/manage 校验当前用户权限。"""
            user = get_current_user()
            node = db.session.get(Node, int(kwargs[node_arg]))
            permission = assert_node_visible(user, node, required)
            g.current_node = node
            g.current_permission = permission
            return func(*args, **kwargs)

        return wrapper

    return decorator
