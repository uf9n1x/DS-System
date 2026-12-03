"""节点级权限装饰器。"""

from functools import wraps

from flask import g
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models.node import Node
from ..services.acl import effective_permission, permission_at_least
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
            if node is None or node.deleted_at is not None:
                raise ApiError('节点不存在', 404)
            permission = effective_permission(user, node)
            if permission is None:
                from ..services.nodes import confidential_ancestor_ids

                if node.id in confidential_ancestor_ids([node]):
                    raise ApiError('节点不存在', 404)
                raise ApiError('没有访问该节点的权限', 403)
            if not permission_at_least(permission, required):
                raise ApiError('没有执行该操作的权限', 403)
            g.current_node = node
            g.current_permission = permission
            return func(*args, **kwargs)

        return wrapper

    return decorator
