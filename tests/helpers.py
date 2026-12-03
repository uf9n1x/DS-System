"""服务层测试的数据构造辅助。"""

from backend.models.acl import NodeAcl
from backend.models.node import Node


def create_node(db_session, name='节点', node_type='category', parent=None,
                is_confidential=False):
    """直接写入节点并补齐物化路径，供权限与树测试使用。"""
    node = Node(
        parent_id=parent.id if parent else None,
        node_type=node_type,
        name=name,
        path='',
        depth=(parent.depth + 1) if parent else 1,
        sort_order=0,
        is_confidential=is_confidential,
    )
    db_session.add(node)
    db_session.flush()
    node.path = f"{parent.path if parent else '/'}{node.id}/"
    db_session.flush()
    return node


def grant(db_session, node, principal_id, permission, principal_type='user',
          granted_by=1):
    """给节点写入一条直接授权。"""
    acl = NodeAcl(
        node_id=node.id,
        principal_type=principal_type,
        principal_id=principal_id,
        permission=permission,
        granted_by=granted_by,
    )
    db_session.add(acl)
    db_session.flush()
    return acl
